# routes/dashboard_routes.py - مسارات لوحة التحكم
from flask import Blueprint, render_template, jsonify, redirect, url_for
from flask_jwt_extended import jwt_required
from sqlalchemy import func
from databases.models import db, Product, Customer, Supplier, SalesInvoice, PurchaseInvoice

dashboard_bp = Blueprint('dashboard', __name__)

@dashboard_bp.route('/')
@dashboard_bp.route('/dashboard')
def dashboard_page():
    """صفحة لوحة التحكم"""
    return render_template('dashboard.html', active_page='dashboard')

@dashboard_bp.route('/api/dashboard/stats', methods=['GET'])
@jwt_required()
def dashboard_stats():
    """API: إحصائيات لوحة التحكم"""
    from datetime import datetime
    
    total_products = Product.query.count()
    low_stock_products = Product.query.filter(Product.current_stock <= Product.min_stock).count()
    total_customers = Customer.query.count()
    total_suppliers = Supplier.query.count()
    
    current_month = datetime.now().month
    current_year = datetime.now().year
    
    monthly_sales = db.session.query(func.sum(SalesInvoice.net_amount)).filter(
        func.extract('month', SalesInvoice.invoice_date) == current_month,
        func.extract('year', SalesInvoice.invoice_date) == current_year,
        SalesInvoice.status != 'cancelled'
    ).scalar() or 0
    
    monthly_purchases = db.session.query(func.sum(PurchaseInvoice.net_amount)).filter(
        func.extract('month', PurchaseInvoice.invoice_date) == current_month,
        func.extract('year', PurchaseInvoice.invoice_date) == current_year,
        PurchaseInvoice.status != 'cancelled'
    ).scalar() or 0
    
    monthly_sales_float = float(monthly_sales)
    monthly_purchases_float = float(monthly_purchases)
    profit = monthly_sales_float - monthly_purchases_float
    profit_margin = (profit / monthly_sales_float * 100) if monthly_sales_float > 0 else 0
    
    return jsonify({
        'total_products': total_products,
        'low_stock_products': low_stock_products,
        'total_customers': total_customers,
        'total_suppliers': total_suppliers,
        'monthly_sales': monthly_sales_float,
        'monthly_expenses': monthly_purchases_float,
        'profit': profit,
        'profit_margin': round(profit_margin, 2),
        'current_month': datetime.now().strftime('%B %Y')
    }), 200

@dashboard_bp.route('/api/dashboard/charts', methods=['GET'])
@jwt_required()
def dashboard_charts():
    """API: بيانات الرسوم البيانية"""
    from datetime import datetime
    from databases.models import SalesInvoiceDetail, Product
    
    monthly_sales_data = []
    current_year = datetime.now().year
    
    for month in range(1, 13):
        sales = db.session.query(func.sum(SalesInvoice.net_amount)).filter(
            func.extract('month', SalesInvoice.invoice_date) == month,
            func.extract('year', SalesInvoice.invoice_date) == current_year,
            SalesInvoice.status != 'cancelled'
        ).scalar() or 0
        monthly_sales_data.append(float(sales))
    
    top_products = db.session.query(
        Product.name,
        func.sum(SalesInvoiceDetail.quantity).label('total_sold')
    ).join(SalesInvoiceDetail).join(SalesInvoice).filter(
        SalesInvoice.status != 'cancelled'
    ).group_by(Product.id).order_by(func.sum(SalesInvoiceDetail.quantity).desc()).limit(5).all()
    
    top_products_data = [{'name': p[0], 'sold': int(p[1])} for p in top_products]
    
    months_names = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 
                   'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']
    
    return jsonify({
        'monthly_sales': monthly_sales_data,
        'months': months_names,
        'top_products': top_products_data
    }), 200

# =====================================================
# مسارات الإجراءات السريعة (Redirects)
# =====================================================

# @dashboard_bp.route('/reports/income-statement')
# def income_statement_redirect():
#     """توجيه إلى تقرير الأرباح"""
#     return redirect('/reports/income-statement')

@dashboard_bp.route('/sales-invoices/add')
def sales_invoice_add_redirect():
    """توجيه إلى إضافة فاتورة مبيعات"""
    return redirect('/sales/invoices/add')

@dashboard_bp.route('/purchase-invoices/add')
def purchase_invoice_add_redirect():
    """توجيه إلى إضافة فاتورة مشتريات"""
    return redirect('/purchase/invoices/add')

@dashboard_bp.route('/products/add')
def product_add_redirect():
    """توجيه إلى إضافة منتج جديد"""
    return redirect('/products/add')

@dashboard_bp.route('/people/employees')
def employees_redirect():
    """توجيه إلى صفحة الموظفين"""
    return redirect('/employees')

@dashboard_bp.route('/cash/withdraw')
def cash_withdraw_redirect():
    """توجيه إلى سحب نقدي"""
    return redirect('/bank/cash/withdraw')

@dashboard_bp.route('/cash/deposit')
def cash_deposit_redirect():
    """توجيه إلى إيداع نقدي"""
    return redirect('/bank/cash/deposit')