# routes/reports_routes.py - مسارات التقارير
from flask import Blueprint, render_template, jsonify, request
from flask_jwt_extended import jwt_required
from databases.models import db, Product, Category, Warehouse, InventoryMovement, SalesInvoice, PurchaseInvoice, ChartOfAccount, JournalEntry, JournalDetail, Customer, Supplier
from datetime import datetime, date, timedelta
from sqlalchemy import func, and_

reports_bp = Blueprint('reports', __name__, url_prefix='/reports')

# =====================================================
# صفحات HTML (Frontend)
# =====================================================

@reports_bp.route('/inventory')
def inventory_report_page():
    """صفحة تقرير المخزون"""
    return render_template('reports/inventory.html', active_page='reports')

@reports_bp.route('/trial-balance')
def trial_balance_page():
    """صفحة ميزان المراجعة"""
    return render_template('reports/trial_balance.html', active_page='reports')

@reports_bp.route('/income-statement')
def income_statement_page():
    """صفحة قائمة الدخل"""
    return render_template('reports/income_statement.html', active_page='reports')

@reports_bp.route('/balance-sheet')
def balance_sheet_page():
    """صفحة المركز المالي"""
    return render_template('reports/balance_sheet.html', active_page='reports')

# =====================================================
# API: تقارير المخزون
# =====================================================

@reports_bp.route('/api/inventory', methods=['GET'])
@jwt_required()
def get_inventory_report():
    """API: تقرير المخزون"""
    category_id = request.args.get('category_id', type=int)
    low_stock_only = request.args.get('low_stock_only', 'false').lower() == 'true'
    
    query = Product.query.filter_by(is_active=True)
    
    if category_id:
        query = query.filter_by(category_id=category_id)
    
    products = query.all()
    
    # حساب إحصائيات المخزون
    total_products = len(products)
    total_value = sum(p.current_stock * p.purchase_price for p in products)
    total_sales_value = sum(p.current_stock * p.selling_price for p in products)
    low_stock_count = sum(1 for p in products if p.current_stock <= p.min_stock)
    out_of_stock_count = sum(1 for p in products if p.current_stock == 0)
    
    # تصفية المنتجات منخفضة المخزون
    if low_stock_only:
        products = [p for p in products if p.current_stock <= p.min_stock]
    
    # إضافة معلومات إضافية لكل منتج
    products_data = []
    for p in products:
        # حساب قيمة المخزون
        stock_value = p.current_stock * p.purchase_price
        potential_revenue = p.current_stock * p.selling_price
        profit_potential = potential_revenue - stock_value
        
        products_data.append({
            'id': p.id,
            'product_code': p.product_code,
            'name': p.name,
            'category': p.category.name if p.category else None,
            'unit': p.unit,
            'current_stock': p.current_stock,
            'min_stock': p.min_stock,
            'purchase_price': float(p.purchase_price),
            'selling_price': float(p.selling_price),
            'stock_value': float(stock_value),
            'potential_revenue': float(potential_revenue),
            'profit_potential': float(profit_potential),
            'stock_status': 'منخفض' if p.current_stock <= p.min_stock else 'جيد' if p.current_stock > 0 else 'نفد'
        })
    
    return jsonify({
        'summary': {
            'total_products': total_products,
            'total_value': float(total_value),
            'total_sales_value': float(total_sales_value),
            'low_stock_count': low_stock_count,
            'out_of_stock_count': out_of_stock_count,
            'average_stock_value': float(total_value / total_products if total_products > 0 else 0)
        },
        'products': products_data
    }), 200

@reports_bp.route('/api/inventory/movements', methods=['GET'])
@jwt_required()
def get_inventory_movements_report():
    """API: تقرير حركات المخزون"""
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    product_id = request.args.get('product_id', type=int)
    
    query = InventoryMovement.query
    
    if start_date:
        query = query.filter(InventoryMovement.created_at >= datetime.strptime(start_date, '%Y-%m-%d'))
    if end_date:
        query = query.filter(InventoryMovement.created_at <= datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1))
    if product_id:
        query = query.filter_by(product_id=product_id)
    
    movements = query.order_by(InventoryMovement.created_at.desc()).limit(500).all()
    
    return jsonify([m.to_dict() for m in movements]), 200

# =====================================================
# API: التقارير المالية
# =====================================================

@reports_bp.route('/api/trial-balance', methods=['GET'])
@jwt_required()
def get_trial_balance_report():
    """API: ميزان المراجعة"""
    as_of_date = request.args.get('as_of_date')
    if as_of_date:
        as_of_date = datetime.strptime(as_of_date, '%Y-%m-%d').date()
    else:
        as_of_date = date.today()
    
    # الحصول على جميع الحسابات النشطة
    accounts = ChartOfAccount.query.filter_by(is_active=True).order_by(ChartOfAccount.account_code).all()
    
    result = []
    total_debit_balance = 0
    total_credit_balance = 0
    
    for account in accounts:
        # حساب رصيد الحساب من القيود المعتمدة
        journal_balance = db.session.query(
            func.sum(JournalDetail.debit - JournalDetail.credit)
        ).join(JournalEntry).filter(
            JournalDetail.account_id == account.id,
            JournalEntry.entry_date <= as_of_date,
            JournalEntry.is_approved == True
        ).scalar() or 0
        
        # الرصيد النهائي = الرصيد الافتتاحي + رصيد القيود
        balance = (account.opening_balance or 0) + journal_balance
        
        # تحديد ما إذا كان الرصيد مدين أم دائن حسب نوع الحساب
        debit_balance = 0
        credit_balance = 0
        
        if account.account_type in ['asset', 'expense']:
            debit_balance = balance if balance > 0 else 0
            credit_balance = abs(balance) if balance < 0 else 0
        else:
            credit_balance = balance if balance > 0 else 0
            debit_balance = abs(balance) if balance < 0 else 0
        
        if balance != 0:
            result.append({
                'account_code': account.account_code,
                'account_name': account.account_name,
                'account_type': account.account_type,
                'account_type_text': 'أصل' if account.account_type == 'asset' else 'التزام' if account.account_type == 'liability' else 'حقوق ملكية' if account.account_type == 'equity' else 'إيراد' if account.account_type == 'revenue' else 'مصروف',
                'opening_balance': float(account.opening_balance or 0),
                'period_movement': float(journal_balance),
                'debit_balance': float(debit_balance),
                'credit_balance': float(credit_balance)
            })
            total_debit_balance += debit_balance
            total_credit_balance += credit_balance
    
    return jsonify({
        'as_of_date': as_of_date.isoformat(),
        'accounts': result,
        'summary': {
            'total_debit_balance': float(total_debit_balance),
            'total_credit_balance': float(total_credit_balance),
            'is_balanced': abs(total_debit_balance - total_credit_balance) < 0.01
        }
    }), 200

@reports_bp.route('/api/income-statement', methods=['GET'])
@jwt_required()
def get_income_statement_report():
    """API: قائمة الدخل (الأرباح والخسائر)"""
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    if start_date:
        start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
    else:
        start_date = date(date.today().year, 1, 1)
    
    if end_date:
        end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
    else:
        end_date = date.today()
    
    # الإيرادات
    revenue_accounts = ChartOfAccount.query.filter_by(account_type='revenue', is_active=True).all()
    revenues = []
    total_revenue = 0
    
    for acc in revenue_accounts:
        # حساب رصيد الإيرادات (الدائن)
        opening_balance = acc.opening_balance or 0
        
        period_credit = db.session.query(func.sum(JournalDetail.credit)).join(JournalEntry).filter(
            JournalDetail.account_id == acc.id,
            JournalEntry.entry_date >= start_date,
            JournalEntry.entry_date <= end_date,
            JournalEntry.is_approved == True
        ).scalar() or 0
        
        period_debit = db.session.query(func.sum(JournalDetail.debit)).join(JournalEntry).filter(
            JournalDetail.account_id == acc.id,
            JournalEntry.entry_date >= start_date,
            JournalEntry.entry_date <= end_date,
            JournalEntry.is_approved == True
        ).scalar() or 0
        
        balance = opening_balance + (period_credit - period_debit)
        
        if balance != 0:
            revenues.append({
                'account_code': acc.account_code,
                'account_name': acc.account_name,
                'amount': float(balance)
            })
            total_revenue += balance
    
    # المصروفات
    expense_accounts = ChartOfAccount.query.filter_by(account_type='expense', is_active=True).all()
    expenses = []
    total_expense = 0
    
    for acc in expense_accounts:
        # حساب رصيد المصروفات (المدين)
        opening_balance = acc.opening_balance or 0
        
        period_debit = db.session.query(func.sum(JournalDetail.debit)).join(JournalEntry).filter(
            JournalDetail.account_id == acc.id,
            JournalEntry.entry_date >= start_date,
            JournalEntry.entry_date <= end_date,
            JournalEntry.is_approved == True
        ).scalar() or 0
        
        period_credit = db.session.query(func.sum(JournalDetail.credit)).join(JournalEntry).filter(
            JournalDetail.account_id == acc.id,
            JournalEntry.entry_date >= start_date,
            JournalEntry.entry_date <= end_date,
            JournalEntry.is_approved == True
        ).scalar() or 0
        
        balance = opening_balance + (period_debit - period_credit)
        
        if balance != 0:
            expenses.append({
                'account_code': acc.account_code,
                'account_name': acc.account_name,
                'amount': float(balance)
            })
            total_expense += balance
    
    net_income = total_revenue - total_expense
    
    return jsonify({
        'period': {
            'start_date': start_date.isoformat(),
            'end_date': end_date.isoformat(),
            'period_name': f"من {start_date.strftime('%d/%m/%Y')} إلى {end_date.strftime('%d/%m/%Y')}"
        },
        'revenues': revenues,
        'total_revenue': float(total_revenue),
        'expenses': expenses,
        'total_expense': float(total_expense),
        'net_income': float(net_income),
        'net_income_type': 'ربح' if net_income > 0 else 'خسارة'
    }), 200

# @reports_bp.route('/api/balance-sheet', methods=['GET'])
# @jwt_required()
# def get_balance_sheet_report():
#     """API: المركز المالي (الميزانية العمومية)"""
#     as_of_date = request.args.get('as_of_date')
#     if as_of_date:
#         as_of_date = datetime.strptime(as_of_date, '%Y-%m-%d').date()
#     else:
#         as_of_date = date.today()
    
#     # الأصول
#     asset_accounts = ChartOfAccount.query.filter_by(account_type='asset', is_active=True).order_by(ChartOfAccount.account_code).all()
#     assets = []
#     total_assets = 0
    
#     for acc in asset_accounts:
#         journal_balance = db.session.query(
#             func.sum(JournalDetail.debit - JournalDetail.credit)
#         ).join(JournalEntry).filter(
#             JournalDetail.account_id == acc.id,
#             JournalEntry.entry_date <= as_of_date,
#             JournalEntry.is_approved == True
#         ).scalar() or 0
        
#         balance = (acc.opening_balance or 0) + journal_balance
        
#         if balance != 0 or not acc.children:
#             assets.append({
#                 'account_code': acc.account_code,
#                 'account_name': acc.account_name,
#                 'balance': float(balance) if balance > 0 else 0
#             })
#             if balance > 0:
#                 total_assets += balance
    
#     # الخصوم
#     liability_accounts = ChartOfAccount.query.filter_by(account_type='liability', is_active=True).order_by(ChartOfAccount.account_code).all()
#     liabilities = []
#     total_liabilities = 0
    
#     for acc in liability_accounts:
#         journal_balance = db.session.query(
#             func.sum(JournalDetail.credit - JournalDetail.debit)
#         ).join(JournalEntry).filter(
#             JournalDetail.account_id == acc.id,
#             JournalEntry.entry_date <= as_of_date,
#             JournalEntry.is_approved == True
#         ).scalar() or 0
        
#         balance = (acc.opening_balance or 0) + journal_balance
        
#         if balance != 0 or not acc.children:
#             liabilities.append({
#                 'account_code': acc.account_code,
#                 'account_name': acc.account_name,
#                 'balance': float(balance) if balance > 0 else 0
#             })
#             if balance > 0:
#                 total_liabilities += balance
    
#     # حقوق الملكية
#     equity_accounts = ChartOfAccount.query.filter_by(account_type='equity', is_active=True).order_by(ChartOfAccount.account_code).all()
#     equities = []
#     total_equity = 0
    
#     for acc in equity_accounts:
#         journal_balance = db.session.query(
#             func.sum(JournalDetail.credit - JournalDetail.debit)
#         ).join(JournalEntry).filter(
#             JournalDetail.account_id == acc.id,
#             JournalEntry.entry_date <= as_of_date,
#             JournalEntry.is_approved == True
#         ).scalar() or 0
        
#         balance = (acc.opening_balance or 0) + journal_balance
        
#         if balance != 0 or not acc.children:
#             equities.append({
#                 'account_code': acc.account_code,
#                 'account_name': acc.account_name,
#                 'balance': float(balance) if balance > 0 else 0
#             })
#             if balance > 0:
#                 total_equity += balance
    
#     # صافي الربح/الخسائر للفترة
#     net_income = total_assets - (total_liabilities + total_equity)
    
#     return jsonify({
#         'as_of_date': as_of_date.isoformat(),
#         'assets': assets,
#         'total_assets': float(total_assets),
#         'liabilities': liabilities,
#         'total_liabilities': float(total_liabilities),
#         'equities': equities,
#         'total_equity': float(total_equity),
#         'net_income': float(net_income),
#         'is_balanced': abs(total_assets - (total_liabilities + total_equity)) < 0.01
#     }), 200

# =====================================================
# API: تقارير العملاء والموردين
# =====================================================

@reports_bp.route('/api/customers/balances', methods=['GET'])
@jwt_required()
def get_customers_balances():
    """API: أرصدة العملاء"""
    customers = Customer.query.filter_by(is_active=True).all()
    
    result = []
    total_balance = 0
    
    for customer in customers:
        # حساب إجمالي المبيعات والمدفوعات
        total_sales = db.session.query(func.sum(SalesInvoice.net_amount)).filter(
            SalesInvoice.customer_id == customer.id,
            SalesInvoice.status != 'cancelled'
        ).scalar() or 0
        
        total_paid = db.session.query(func.sum(SalesInvoice.paid_amount)).filter(
            SalesInvoice.customer_id == customer.id,
            SalesInvoice.status != 'cancelled'
        ).scalar() or 0
        
        balance = total_sales - total_paid
        total_balance += balance
        
        result.append({
            'id': customer.id,
            'customer_code': customer.customer_code,
            'name': customer.name,
            'phone': customer.phone,
            'total_sales': float(total_sales),
            'total_paid': float(total_paid),
            'balance': float(balance)
        })
    
    return jsonify({
        'customers': result,
        'summary': {
            'total_customers': len(result),
            'total_balance': float(total_balance),
            'customers_with_balance': len([c for c in result if c['balance'] > 0])
        }
    }), 200

@reports_bp.route('/api/suppliers/balances', methods=['GET'])
@jwt_required()
def get_suppliers_balances():
    """API: أرصدة الموردين"""
    suppliers = Supplier.query.filter_by(is_active=True).all()
    
    result = []
    total_balance = 0
    
    for supplier in suppliers:
        # حساب إجمالي المشتريات والمدفوعات
        total_purchases = db.session.query(func.sum(PurchaseInvoice.net_amount)).filter(
            PurchaseInvoice.supplier_id == supplier.id,
            PurchaseInvoice.status != 'cancelled'
        ).scalar() or 0
        
        total_paid = db.session.query(func.sum(PurchaseInvoice.paid_amount)).filter(
            PurchaseInvoice.supplier_id == supplier.id,
            PurchaseInvoice.status != 'cancelled'
        ).scalar() or 0
        
        balance = total_purchases - total_paid
        total_balance += balance
        
        result.append({
            'id': supplier.id,
            'supplier_code': supplier.supplier_code,
            'name': supplier.name,
            'phone': supplier.phone,
            'total_purchases': float(total_purchases),
            'total_paid': float(total_paid),
            'balance': float(balance)
        })
    
    return jsonify({
        'suppliers': result,
        'summary': {
            'total_suppliers': len(result),
            'total_balance': float(total_balance)
        }
    }), 200

# =====================================================
# API: تقارير المبيعات والمشتريات
# =====================================================

@reports_bp.route('/api/sales/summary', methods=['GET'])
@jwt_required()
def get_sales_summary():
    """API: ملخص المبيعات"""
    period = request.args.get('period', 'month')  # day, week, month, year
    
    today = date.today()
    
    if period == 'day':
        start_date = today
        end_date = today
    elif period == 'week':
        start_date = today - timedelta(days=7)
        end_date = today
    elif period == 'year':
        start_date = date(today.year, 1, 1)
        end_date = today
    else:  # month
        start_date = date(today.year, today.month, 1)
        end_date = today
    
    # مبيعات اليوم/الشهر/السنة
    sales = db.session.query(
        func.sum(SalesInvoice.net_amount).label('total'),
        func.count(SalesInvoice.id).label('count'),
        func.avg(SalesInvoice.net_amount).label('average')
    ).filter(
        SalesInvoice.invoice_date >= start_date,
        SalesInvoice.invoice_date <= end_date,
        SalesInvoice.status != 'cancelled'
    ).first()
    
    # المبيعات اليومية للشهر الحالي (للرسم البياني)
    daily_sales = []
    if period == 'month':
        for day in range(1, today.day + 1):
            day_date = date(today.year, today.month, day)
            day_total = db.session.query(func.sum(SalesInvoice.net_amount)).filter(
                SalesInvoice.invoice_date == day_date,
                SalesInvoice.status != 'cancelled'
            ).scalar() or 0
            daily_sales.append({
                'day': day,
                'total': float(day_total)
            })
    
    # أفضل المنتجات مبيعاً
    from databases.models import SalesInvoiceDetail
    top_products = db.session.query(
        Product.name,
        func.sum(SalesInvoiceDetail.quantity).label('total_quantity'),
        func.sum(SalesInvoiceDetail.total_price).label('total_amount')
    ).join(SalesInvoiceDetail).join(SalesInvoice).filter(
        SalesInvoice.invoice_date >= start_date,
        SalesInvoice.invoice_date <= end_date,
        SalesInvoice.status != 'cancelled'
    ).group_by(Product.id).order_by(func.sum(SalesInvoiceDetail.total_price).desc()).limit(10).all()
   
    return jsonify({
        'period': period,
        'start_date': start_date.isoformat(),
        'end_date': end_date.isoformat(),
        'summary': {
            'total_sales': float(sales.total or 0),
            'invoice_count': sales.count or 0,
            'average_invoice': float(sales.average or 0)
        },
        'daily_sales': daily_sales,
        'top_products': [{
            'name': p[0],
            'quantity': int(p[1]),
            'amount': float(p[2])
        } for p in top_products]
    }), 200

@reports_bp.route('/api/purchases/summary', methods=['GET'])
@jwt_required()
def get_purchases_summary():
    """API: ملخص المشتريات"""
    period = request.args.get('period', 'month')
    
    today = date.today()
    
    if period == 'day':
        start_date = today
        end_date = today
    elif period == 'week':
        start_date = today - timedelta(days=7)
        end_date = today
    elif period == 'year':
        start_date = date(today.year, 1, 1)
        end_date = today
    else:
        start_date = date(today.year, today.month, 1)
        end_date = today
    
    purchases = db.session.query(
        func.sum(PurchaseInvoice.net_amount).label('total'),
        func.count(PurchaseInvoice.id).label('count')
    ).filter(
        PurchaseInvoice.invoice_date >= start_date,
        PurchaseInvoice.invoice_date <= end_date,
        PurchaseInvoice.status != 'cancelled'
    ).first()
    
    return jsonify({
        'period': period,
        'start_date': start_date.isoformat(),
        'end_date': end_date.isoformat(),
        'total_purchases': float(purchases.total or 0),
        'invoice_count': purchases.count or 0
    }), 200

# =====================================================
# API: البيانات المساعدة للتقارير
# =====================================================

@reports_bp.route('/api/categories', methods=['GET'])
@jwt_required()
def get_report_categories():
    """API: قائمة التصنيفات للتقارير"""
    categories = Category.query.all()
    return jsonify([{'id': c.id, 'name': c.name} for c in categories]), 200

@reports_bp.route('/api/products', methods=['GET'])
@jwt_required()
def get_report_products():
    """API: قائمة المنتجات للتقارير"""
    products = Product.query.filter_by(is_active=True).all()
    return jsonify([{'id': p.id, 'name': p.name, 'product_code': p.product_code} for p in products]), 200

# أضف هذه الدالة إلى routes/reports_routes.py

@reports_bp.route('/api/balance-sheet', methods=['GET'])
@jwt_required()
def get_balance_sheet_report():
    """API: المركز المالي (الميزانية العمومية)"""
    as_of_date = request.args.get('as_of_date')
    if as_of_date:
        as_of_date = datetime.strptime(as_of_date, '%Y-%m-%d').date()
    else:
        as_of_date = date.today()
    
    # الأصول
    asset_accounts = ChartOfAccount.query.filter_by(account_type='asset', is_active=True).order_by(ChartOfAccount.account_code).all()
    assets = []
    total_assets = 0
    
    for acc in asset_accounts:
        # حساب رصيد الحساب حتى تاريخ معين
        journal_balance = db.session.query(
            func.sum(JournalDetail.debit - JournalDetail.credit)
        ).join(JournalEntry).filter(
            JournalDetail.account_id == acc.id,
            JournalEntry.entry_date <= as_of_date,
            JournalEntry.is_approved == True
        ).scalar() or 0
        
        balance = (acc.opening_balance or 0) + journal_balance
        
        # إظهار الحسابات الرئيسية فقط أو الحسابات التي لها رصيد
        if balance != 0 or not acc.children:
            assets.append({
                'account_code': acc.account_code,
                'account_name': acc.account_name,
                'balance': float(balance) if balance > 0 else 0
            })
            if balance > 0:
                total_assets += balance
    
    # الخصوم
    liability_accounts = ChartOfAccount.query.filter_by(account_type='liability', is_active=True).order_by(ChartOfAccount.account_code).all()
    liabilities = []
    total_liabilities = 0
    
    for acc in liability_accounts:
        journal_balance = db.session.query(
            func.sum(JournalDetail.credit - JournalDetail.debit)
        ).join(JournalEntry).filter(
            JournalDetail.account_id == acc.id,
            JournalEntry.entry_date <= as_of_date,
            JournalEntry.is_approved == True
        ).scalar() or 0
        
        balance = (acc.opening_balance or 0) + journal_balance
        
        if balance != 0 or not acc.children:
            liabilities.append({
                'account_code': acc.account_code,
                'account_name': acc.account_name,
                'balance': float(balance) if balance > 0 else 0
            })
            if balance > 0:
                total_liabilities += balance
    
    # حقوق الملكية
    equity_accounts = ChartOfAccount.query.filter_by(account_type='equity', is_active=True).order_by(ChartOfAccount.account_code).all()
    equities = []
    total_equity = 0
    
    for acc in equity_accounts:
        journal_balance = db.session.query(
            func.sum(JournalDetail.credit - JournalDetail.debit)
        ).join(JournalEntry).filter(
            JournalDetail.account_id == acc.id,
            JournalEntry.entry_date <= as_of_date,
            JournalEntry.is_approved == True
        ).scalar() or 0
        
        balance = (acc.opening_balance or 0) + journal_balance
        
        if balance != 0 or not acc.children:
            equities.append({
                'account_code': acc.account_code,
                'account_name': acc.account_name,
                'balance': float(balance) if balance > 0 else 0
            })
            if balance > 0:
                total_equity += balance
    
    # صافي الربح/الخسائر للفترة (من قائمة الدخل)
    # حساب إيرادات ومصروفات الفترة
    start_date = date(as_of_date.year, 1, 1)
    
    # الإيرادات
    revenue_balance = 0
    revenue_accounts = ChartOfAccount.query.filter_by(account_type='revenue', is_active=True).all()
    for acc in revenue_accounts:
        journal_balance = db.session.query(
            func.sum(JournalDetail.credit - JournalDetail.debit)
        ).join(JournalEntry).filter(
            JournalDetail.account_id == acc.id,
            JournalEntry.entry_date >= start_date,
            JournalEntry.entry_date <= as_of_date,
            JournalEntry.is_approved == True
        ).scalar() or 0
        revenue_balance += journal_balance
    
    # المصروفات
    expense_balance = 0
    expense_accounts = ChartOfAccount.query.filter_by(account_type='expense', is_active=True).all()
    for acc in expense_accounts:
        journal_balance = db.session.query(
            func.sum(JournalDetail.debit - JournalDetail.credit)
        ).join(JournalEntry).filter(
            JournalDetail.account_id == acc.id,
            JournalEntry.entry_date >= start_date,
            JournalEntry.entry_date <= as_of_date,
            JournalEntry.is_approved == True
        ).scalar() or 0
        expense_balance += journal_balance
    
    net_income = revenue_balance - expense_balance
    
    return jsonify({
        'as_of_date': as_of_date.isoformat(),
        'assets': assets,
        'total_assets': float(total_assets),
        'liabilities': liabilities,
        'total_liabilities': float(total_liabilities),
        'equities': equities,
        'total_equity': float(total_equity),
        'net_income': float(net_income),
        'is_balanced': abs(total_assets - (total_liabilities + total_equity)) < 0.01
    }), 200