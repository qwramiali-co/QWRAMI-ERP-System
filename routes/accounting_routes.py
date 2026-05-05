# routes/accounting_routes.py - مسارات الحسابات والمالية
from flask import Blueprint, render_template, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from databases.models import db, ChartOfAccount, JournalEntry, JournalDetail, ReconciliationEntry, FiscalYear, BankAccount, User, Currency
from datetime import datetime, date
from functools import wraps
from sqlalchemy import func

accounting_bp = Blueprint('accounting', __name__, url_prefix='/accounting')

# دالة للتحقق من صلاحيات مدير النظام
def admin_required():
    def decorator(f):
        @wraps(f)
        @jwt_required()
        def decorated(*args, **kwargs):
            user_id = get_jwt_identity()
            user = User.query.get(user_id)
            if not user or not user.role or user.role.name != 'مدير النظام':
                return jsonify({'error': 'غير مصرح بالوصول'}), 403
            return f(*args, **kwargs)
        return decorated
    return decorator

# =====================================================
# صفحات HTML (Frontend)
# =====================================================

@accounting_bp.route('/chart-of-accounts')
def chart_of_accounts_page():
    """صفحة دليل الحسابات"""
    return render_template('accounting/chart_of_accounts.html', active_page='accounting')

@accounting_bp.route('/journal-entries')
def journal_entries_page():
    """صفحة القيود اليومية"""
    return render_template('accounting/journal_entries.html', active_page='accounting')

@accounting_bp.route('/reconciliation')
def reconciliation_page():
    """صفحة قيود التسوية"""
    return render_template('accounting/reconciliation.html', active_page='accounting')

# =====================================================
# API: دليل الحسابات (Chart of Accounts)
# =====================================================

@accounting_bp.route('/api/chart-of-accounts', methods=['GET'])
@jwt_required()
def get_chart_of_accounts():
    """API: الحصول على دليل الحسابات (شجرة)"""
    accounts = ChartOfAccount.query.filter_by(parent_id=None).order_by(ChartOfAccount.account_code).all()
    return jsonify([a.to_dict() for a in accounts]), 200

@accounting_bp.route('/api/chart-of-accounts/flat', methods=['GET'])
@jwt_required()
def get_chart_of_accounts_flat():
    """API: الحصول على دليل الحسابات (مسطح)"""
    accounts = ChartOfAccount.query.order_by(ChartOfAccount.account_code).all()
    return jsonify([a.to_dict() for a in accounts]), 200

@accounting_bp.route('/api/chart-of-accounts/<int:account_id>', methods=['GET'])
@jwt_required()
def get_account(account_id):
    """API: بيانات حساب محدد"""
    account = ChartOfAccount.query.get_or_404(account_id)
    return jsonify(account.to_dict()), 200

@accounting_bp.route('/api/chart-of-accounts', methods=['POST'])
@jwt_required()
@admin_required()
def create_account():
    """API: إنشاء حساب جديد"""
    data = request.get_json()
    
    if ChartOfAccount.query.filter_by(account_code=data.get('account_code')).first():
        return jsonify({'error': 'كود الحساب موجود مسبقاً'}), 400
    
    account = ChartOfAccount(
        account_code=data.get('account_code'),
        account_name=data.get('account_name'),
        account_name_ar=data.get('account_name_ar'),
        account_name_en=data.get('account_name_en'),
        account_type=data.get('account_type'),
        parent_id=data.get('parent_id'),
        level=data.get('level', 1),
        currency_id=data.get('currency_id'),
        opening_balance=data.get('opening_balance', 0),
        opening_balance_date=datetime.strptime(data.get('opening_balance_date'), '%Y-%m-%d').date() if data.get('opening_balance_date') else None,
        notes=data.get('notes')
    )
    
    db.session.add(account)
    db.session.commit()
    
    return jsonify({'message': 'تم إضافة الحساب', 'account': account.to_dict()}), 201

@accounting_bp.route('/api/chart-of-accounts/<int:account_id>', methods=['PUT'])
@jwt_required()
@admin_required()
def update_account(account_id):
    """API: تحديث حساب"""
    account = ChartOfAccount.query.get_or_404(account_id)
    data = request.get_json()
    
    allowed_fields = ['account_name', 'account_name_ar', 'account_name_en', 'account_type', 
                     'parent_id', 'is_active', 'currency_id', 'notes']
    for field in allowed_fields:
        if field in data and data[field] is not None:
            setattr(account, field, data[field])
    
    db.session.commit()
    return jsonify({'message': 'تم تحديث الحساب', 'account': account.to_dict()}), 200

@accounting_bp.route('/api/chart-of-accounts/<int:account_id>', methods=['DELETE'])
@jwt_required()
@admin_required()
def delete_account(account_id):
    """API: حذف حساب"""
    account = ChartOfAccount.query.get_or_404(account_id)
    if account.children:
        return jsonify({'error': 'لا يمكن حذف حساب له حسابات فرعية'}), 400
    db.session.delete(account)
    db.session.commit()
    return jsonify({'message': 'تم حذف الحساب'}), 200

# =====================================================
# API: القيود اليومية (Journal Entries)
# =====================================================

@accounting_bp.route('/api/journal-entries', methods=['GET'])
@jwt_required()
def get_journal_entries():
    """API: قائمة القيود اليومية"""
    limit = request.args.get('limit', 100, type=int)
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    query = JournalEntry.query
    if start_date:
        query = query.filter(JournalEntry.entry_date >= datetime.strptime(start_date, '%Y-%m-%d').date())
    if end_date:
        query = query.filter(JournalEntry.entry_date <= datetime.strptime(end_date, '%Y-%m-%d').date())
    
    entries = query.order_by(JournalEntry.id.desc()).limit(limit).all()
    return jsonify([e.to_dict() for e in entries]), 200

@accounting_bp.route('/api/journal-entries/<int:entry_id>', methods=['GET'])
@jwt_required()
def get_journal_entry(entry_id):
    """API: قيد يومي محدد"""
    entry = JournalEntry.query.get_or_404(entry_id)
    return jsonify(entry.to_dict()), 200

@accounting_bp.route('/api/journal-entries', methods=['POST'])
@jwt_required()
def create_journal_entry():
    """API: إنشاء قيد يومي جديد"""
    data = request.get_json()
    user_id = get_jwt_identity()
    
    # التحقق من توازن القيد
    total_debit = sum(item.get('debit', 0) for item in data.get('details', []))
    total_credit = sum(item.get('credit', 0) for item in data.get('details', []))
    
    if abs(total_debit - total_credit) > 0.01:
        return jsonify({'error': 'مجموع المدين لا يساوي مجموع الدائن'}), 400
    
    entry = JournalEntry(
        entry_number=JournalEntry.generate_number(),
        entry_date=datetime.strptime(data.get('entry_date'), '%Y-%m-%d').date(),
        fiscal_year_id=data.get('fiscal_year_id'),
        description=data.get('description'),
        reference=data.get('reference'),
        reference_type=data.get('reference_type'),
        entry_type=data.get('entry_type', 'normal'),
        notes=data.get('notes'),
        created_by=user_id
    )
    
    db.session.add(entry)
    db.session.flush()
    
    for item in data.get('details', []):
        detail = JournalDetail(
            journal_entry_id=entry.id,
            account_id=item.get('account_id'),
            debit=item.get('debit', 0),
            credit=item.get('credit', 0),
            notes=item.get('notes'),
            cost_center=item.get('cost_center')
        )
        db.session.add(detail)
    
    db.session.commit()
    
    return jsonify({'message': 'تم إنشاء القيد', 'entry': entry.to_dict()}), 201

@accounting_bp.route('/api/journal-entries/<int:entry_id>/approve', methods=['POST'])
@jwt_required()
def approve_journal_entry(entry_id):
    """API: اعتماد قيد يومي"""
    entry = JournalEntry.query.get_or_404(entry_id)
    user_id = get_jwt_identity()
    
    if entry.is_approved:
        return jsonify({'error': 'القيد معتمد بالفعل'}), 400
    
    entry.is_approved = True
    entry.approved_by = user_id
    entry.approved_at = datetime.utcnow()
    db.session.commit()
    
    return jsonify({'message': 'تم اعتماد القيد', 'entry': entry.to_dict()}), 200

@accounting_bp.route('/api/journal-entries/<int:entry_id>', methods=['DELETE'])
@jwt_required()
@admin_required()
def delete_journal_entry(entry_id):
    """API: حذف قيد يومي"""
    entry = JournalEntry.query.get_or_404(entry_id)
    if entry.is_approved:
        return jsonify({'error': 'لا يمكن حذف قيد معتمد'}), 400
    db.session.delete(entry)
    db.session.commit()
    return jsonify({'message': 'تم حذف القيد'}), 200

# =====================================================
# API: قيود التسوية (Reconciliation)
# =====================================================

@accounting_bp.route('/api/reconciliations', methods=['GET'])
@jwt_required()
def get_reconciliations():
    """API: قائمة قيود التسوية"""
    reconciliations = ReconciliationEntry.query.order_by(ReconciliationEntry.id.desc()).all()
    return jsonify([r.to_dict() for r in reconciliations]), 200

@accounting_bp.route('/api/reconciliations', methods=['POST'])
@jwt_required()
def create_reconciliation():
    """API: إنشاء قيد تسوية جديد"""
    data = request.get_json()
    user_id = get_jwt_identity()
    
    # الحصول على رصيد النظام للحساب
    account = ChartOfAccount.query.get(data.get('account_id'))
    system_balance = account.balance if account else 0
    
    reconciliation = ReconciliationEntry(
        reconciliation_number=ReconciliationEntry.generate_number(),
        account_id=data.get('account_id'),
        bank_account_id=data.get('bank_account_id'),
        reconciliation_date=datetime.strptime(data.get('reconciliation_date'), '%Y-%m-%d').date(),
        bank_statement_balance=data.get('bank_statement_balance', 0),
        system_balance=system_balance,
        difference=data.get('bank_statement_balance', 0) - system_balance,
        bank_reference=data.get('bank_reference'),
        notes=data.get('notes'),
        created_by=user_id
    )
    
    db.session.add(reconciliation)
    db.session.commit()
    
    return jsonify({'message': 'تم إنشاء قيد التسوية', 'reconciliation': reconciliation.to_dict()}), 201

@accounting_bp.route('/api/reconciliations/<int:rec_id>/complete', methods=['POST'])
@jwt_required()
def complete_reconciliation(rec_id):
    """API: إكمال التسوية وإنشاء قيد محاسبي"""
    data = request.get_json()
    user_id = get_jwt_identity()
    
    reconciliation = ReconciliationEntry.query.get_or_404(rec_id)
    
    if reconciliation.is_reconciled:
        return jsonify({'error': 'التسوية مكتملة بالفعل'}), 400
    
    # إنشاء قيد يومي للتسوية
    entry = JournalEntry(
        entry_number=JournalEntry.generate_number(),
        entry_date=date.today(),
        description=f'تسوية حساب {reconciliation.account.account_name} - كشف البنك رقم {reconciliation.bank_reference}',
        reference=reconciliation.reconciliation_number,
        reference_type='reconciliation',
        entry_type='adjustment',
        created_by=user_id
    )
    
    db.session.add(entry)
    db.session.flush()
    
    # إضافة تفاصيل القيد (إذا كان هناك فرق)
    if reconciliation.difference != 0:
        if reconciliation.difference > 0:
            # الفرق موجب - إضافة حساب الفروقات
            detail = JournalDetail(
                journal_entry_id=entry.id,
                account_id=reconciliation.account_id,
                debit=abs(reconciliation.difference),
                credit=0,
                notes='فروقات تسوية بنكية'
            )
        else:
            detail = JournalDetail(
                journal_entry_id=entry.id,
                account_id=reconciliation.account_id,
                debit=0,
                credit=abs(reconciliation.difference),
                notes='فروقات تسوية بنكية'
            )
        db.session.add(detail)
    
    reconciliation.journal_entry_id = entry.id
    reconciliation.is_reconciled = True
    reconciliation.reconciled_by = user_id
    reconciliation.reconciled_at = datetime.utcnow()
    
    db.session.commit()
    
    return jsonify({
        'message': 'تم إكمال التسوية وإنشاء القيد المحاسبي',
        'reconciliation': reconciliation.to_dict(),
        'journal_entry': entry.to_dict()
    }), 200

# =====================================================
# API: السنوات المالية (Fiscal Years)
# =====================================================

@accounting_bp.route('/api/fiscal-years', methods=['GET'])
@jwt_required()
def get_fiscal_years():
    """API: قائمة السنوات المالية"""
    years = FiscalYear.query.order_by(FiscalYear.start_date.desc()).all()
    return jsonify([y.to_dict() for y in years]), 200

@accounting_bp.route('/api/fiscal-years/current', methods=['GET'])
@jwt_required()
def get_current_fiscal_year():
    """API: السنة المالية الحالية"""
    current = FiscalYear.query.filter_by(is_current=True).first()
    if current:
        return jsonify(current.to_dict()), 200
    return jsonify({'error': 'لا توجد سنة مالية حالية'}), 404

# =====================================================
# API: التقارير المالية
# =====================================================

@accounting_bp.route('/api/reports/trial-balance', methods=['GET'])
@jwt_required()
def get_trial_balance():
    """API: ميزان المراجعة"""
    as_of_date = request.args.get('as_of_date')
    if as_of_date:
        as_of_date = datetime.strptime(as_of_date, '%Y-%m-%d').date()
    else:
        as_of_date = date.today()
    
    accounts = ChartOfAccount.query.filter_by(is_active=True).all()
    result = []
    
    for account in accounts:
        # حساب مجموع المدين والدائن من القيود
        total_debit = db.session.query(func.sum(JournalDetail.debit)).join(JournalEntry).filter(
            JournalDetail.account_id == account.id,
            JournalEntry.entry_date <= as_of_date,
            JournalEntry.is_approved == True
        ).scalar() or 0
        
        total_credit = db.session.query(func.sum(JournalDetail.credit)).join(JournalEntry).filter(
            JournalDetail.account_id == account.id,
            JournalEntry.entry_date <= as_of_date,
            JournalEntry.is_approved == True
        ).scalar() or 0
        
        balance = total_debit - total_credit + (account.opening_balance or 0)
        
        result.append({
            'account_code': account.account_code,
            'account_name': account.account_name,
            'account_type': account.account_type,
            'opening_balance': float(account.opening_balance or 0),
            'total_debit': float(total_debit),
            'total_credit': float(total_credit),
            'balance': float(balance),
            'debit_balance': float(balance) if balance > 0 and account.account_type in ['asset', 'expense'] else 0,
            'credit_balance': float(abs(balance)) if balance < 0 and account.account_type in ['liability', 'equity', 'revenue'] else 0
        })
    
    return jsonify({
        'as_of_date': as_of_date.isoformat(),
        'accounts': result,
        'total_debit': sum(r['debit_balance'] for r in result),
        'total_credit': sum(r['credit_balance'] for r in result)
    }), 200

@accounting_bp.route('/api/reports/income-statement', methods=['GET'])
@jwt_required()
def get_income_statement():
    """API: قائمة الدخل (الأرباح والخسائر)"""
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    if start_date:
        start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
    if end_date:
        end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
    
    # الإيرادات
    revenue_accounts = ChartOfAccount.query.filter_by(account_type='revenue', is_active=True).all()
    revenues = []
    total_revenue = 0
    
    for acc in revenue_accounts:
        total = db.session.query(func.sum(JournalDetail.credit) - func.sum(JournalDetail.debit)).join(JournalEntry).filter(
            JournalDetail.account_id == acc.id,
            JournalEntry.entry_date >= start_date if start_date else True,
            JournalEntry.entry_date <= end_date if end_date else True,
            JournalEntry.is_approved == True
        ).scalar() or 0
        if total != 0:
            revenues.append({'account_name': acc.account_name, 'amount': float(total)})
            total_revenue += float(total)
    
    # المصروفات
    expense_accounts = ChartOfAccount.query.filter_by(account_type='expense', is_active=True).all()
    expenses = []
    total_expense = 0
    
    for acc in expense_accounts:
        total = db.session.query(func.sum(JournalDetail.debit) - func.sum(JournalDetail.credit)).join(JournalEntry).filter(
            JournalDetail.account_id == acc.id,
            JournalEntry.entry_date >= start_date if start_date else True,
            JournalEntry.entry_date <= end_date if end_date else True,
            JournalEntry.is_approved == True
        ).scalar() or 0
        if total != 0:
            expenses.append({'account_name': acc.account_name, 'amount': float(total)})
            total_expense += float(total)
    
    net_income = total_revenue - total_expense
    
    return jsonify({
        'start_date': start_date.isoformat() if start_date else None,
        'end_date': end_date.isoformat() if end_date else None,
        'revenues': revenues,
        'total_revenue': total_revenue,
        'expenses': expenses,
        'total_expense': total_expense,
        'net_income': net_income,
        'net_income_type': 'ربح' if net_income > 0 else 'خسارة'
    }), 200