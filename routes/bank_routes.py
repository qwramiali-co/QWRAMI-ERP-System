# routes/bank_routes.py - مسارات إدارة الصندوق والبنوك
from flask import Blueprint, render_template, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from databases.models import db, CashRegister, CashMovement, BankAccount, BankTransaction, User, Currency
from datetime import datetime, date
from functools import wraps
from sqlalchemy import func

bank_bp = Blueprint('bank', __name__, url_prefix='/bank')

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

@bank_bp.route('/cash')
def cash_page():
    """صفحة إدارة الصندوق"""
    return render_template('bank/cash.html', active_page='bank')

@bank_bp.route('/bank-accounts')
def bank_accounts_page():
    """صفحة إدارة الحسابات البنكية"""
    return render_template('bank/accounts.html', active_page='bank')

# =====================================================
# API: الصندوق (Cash Register)
# =====================================================

@bank_bp.route('/api/cash/registers', methods=['GET'])
@jwt_required()
def get_cash_registers():
    """API: قائمة صناديق الخزينة"""
    registers = CashRegister.query.all()
    return jsonify([r.to_dict() for r in registers]), 200

@bank_bp.route('/api/cash/register', methods=['GET'])
@jwt_required()
def get_active_cash_register():
    """API: الحصول على الصندوق النشط الحالي"""
    active_register = CashRegister.query.filter_by(status='open').first()
    if active_register:
        return jsonify(active_register.to_dict()), 200
    return jsonify({'status': 'closed', 'message': 'لا يوجد صندوق مفتوح'}), 200

@bank_bp.route('/api/cash/register/open', methods=['POST'])
@jwt_required()
def open_cash_register():
    """API: فتح صندوق جديد"""
    data = request.get_json()
    user_id = get_jwt_identity()
    
    # التحقق من وجود صندوق مفتوح
    active = CashRegister.query.filter_by(status='open').first()
    if active:
        return jsonify({'error': 'يوجد صندوق مفتوح بالفعل. يرجى إغلاقه أولاً'}), 400
    
    register = CashRegister(
        code=data.get('code') or CashRegister.generate_code(),
        name=data.get('name'),
        cashier_id=user_id,
        opening_balance=data.get('opening_balance', 0),
        current_balance=data.get('opening_balance', 0),
        status='open',
        opened_at=datetime.utcnow(),
        opened_by=user_id,
        notes=data.get('notes')
    )
    
    db.session.add(register)
    db.session.commit()
    
    return jsonify({'message': 'تم فتح الصندوق بنجاح', 'register': register.to_dict()}), 201

@bank_bp.route('/api/cash/register/<int:register_id>/close', methods=['POST'])
@jwt_required()
def close_cash_register(register_id):
    """API: إغلاق الصندوق"""
    data = request.get_json()
    user_id = get_jwt_identity()
    
    register = CashRegister.query.get_or_404(register_id)
    
    if register.status == 'closed':
        return jsonify({'error': 'الصندوق مغلق بالفعل'}), 400
    
    register.status = 'closed'
    register.closed_at = datetime.utcnow()
    register.closed_by = user_id
    register.expected_close_balance = data.get('expected_close_balance', register.current_balance)
    
    db.session.commit()
    
    return jsonify({'message': 'تم إغلاق الصندوق بنجاح', 'register': register.to_dict()}), 200

@bank_bp.route('/api/cash/movements', methods=['GET'])
@jwt_required()
def get_cash_movements():
    """API: قائمة حركات الصندوق"""
    register_id = request.args.get('register_id', type=int)
    limit = request.args.get('limit', 100, type=int)
    
    query = CashMovement.query
    if register_id:
        query = query.filter_by(cash_register_id=register_id)
    
    movements = query.order_by(CashMovement.id.desc()).limit(limit).all()
    return jsonify([m.to_dict() for m in movements]), 200

@bank_bp.route('/api/cash/movements', methods=['POST'])
@jwt_required()
def create_cash_movement():
    """API: إنشاء حركة صندوق (إيداع/سحب)"""
    data = request.get_json()
    user_id = get_jwt_identity()
    
    # التحقق من وجود صندوق مفتوح
    active_register = CashRegister.query.filter_by(status='open').first()
    if not active_register:
        return jsonify({'error': 'لا يوجد صندوق مفتوح. يرجى فتح الصندوق أولاً'}), 400
    
    movement = CashMovement(
        cash_register_id=active_register.id,
        movement_number=CashMovement.generate_number(),
        movement_type=data.get('movement_type'),
        amount=data.get('amount'),
        reference_type=data.get('reference_type'),
        reference_id=data.get('reference_id'),
        reference_number=data.get('reference_number'),
        payment_method=data.get('payment_method', 'cash'),
        notes=data.get('notes'),
        created_by=user_id
    )
    
    # تحديث رصيد الصندوق
    if movement.movement_type == 'in':
        active_register.current_balance += movement.amount
    else:
        if active_register.current_balance < movement.amount:
            return jsonify({'error': 'الرصيد غير كافٍ'}), 400
        active_register.current_balance -= movement.amount
    
    db.session.add(movement)
    db.session.commit()
    
    return jsonify({'message': 'تم تسجيل الحركة', 'movement': movement.to_dict(), 'balance': float(active_register.current_balance)}), 201

@bank_bp.route('/api/cash/stats', methods=['GET'])
@jwt_required()
def get_cash_stats():
    """API: إحصائيات الصندوق"""
    # إجمالي الإيداعات اليوم
    today = date.today()
    today_deposits = db.session.query(func.sum(CashMovement.amount)).filter(
        func.date(CashMovement.created_at) == today,
        CashMovement.movement_type == 'in'
    ).scalar() or 0
    
    today_withdrawals = db.session.query(func.sum(CashMovement.amount)).filter(
        func.date(CashMovement.created_at) == today,
        CashMovement.movement_type == 'out'
    ).scalar() or 0
    
    # إجمالي الشهر
    current_month = datetime.now().month
    current_year = datetime.now().year
    month_deposits = db.session.query(func.sum(CashMovement.amount)).filter(
        func.extract('month', CashMovement.created_at) == current_month,
        func.extract('year', CashMovement.created_at) == current_year,
        CashMovement.movement_type == 'in'
    ).scalar() or 0
    
    month_withdrawals = db.session.query(func.sum(CashMovement.amount)).filter(
        func.extract('month', CashMovement.created_at) == current_month,
        func.extract('year', CashMovement.created_at) == current_year,
        CashMovement.movement_type == 'out'
    ).scalar() or 0
    
    return jsonify({
        'today_deposits': float(today_deposits),
        'today_withdrawals': float(today_withdrawals),
        'today_net': float(today_deposits - today_withdrawals),
        'month_deposits': float(month_deposits),
        'month_withdrawals': float(month_withdrawals),
        'month_net': float(month_deposits - month_withdrawals)
    }), 200

# =====================================================
# API: الحسابات البنكية (Bank Accounts)
# =====================================================

@bank_bp.route('/api/accounts', methods=['GET'])
@jwt_required()
def get_bank_accounts():
    """API: قائمة الحسابات البنكية"""
    accounts = BankAccount.query.all()
    return jsonify([a.to_dict() for a in accounts]), 200

@bank_bp.route('/api/accounts/<int:account_id>', methods=['GET'])
@jwt_required()
def get_bank_account(account_id):
    """API: بيانات حساب بنكي محدد"""
    account = BankAccount.query.get_or_404(account_id)
    return jsonify(account.to_dict()), 200

@bank_bp.route('/api/accounts', methods=['POST'])
@jwt_required()
@admin_required()
def create_bank_account():
    """API: إنشاء حساب بنكي جديد"""
    data = request.get_json()
    
    if BankAccount.query.filter_by(account_number=data.get('account_number')).first():
        return jsonify({'error': 'رقم الحساب موجود مسبقاً'}), 400
    
    account = BankAccount(
        account_number=data.get('account_number'),
        account_name=data.get('account_name'),
        bank_name=data.get('bank_name'),
        iban=data.get('iban'),
        swift_code=data.get('swift_code'),
        currency_id=data.get('currency_id'),
        current_balance=data.get('current_balance', 0),
        is_active=data.get('is_active', True),
        notes=data.get('notes')
    )
    
    db.session.add(account)
    db.session.commit()
    
    return jsonify({'message': 'تم إضافة الحساب البنكي', 'account': account.to_dict()}), 201

@bank_bp.route('/api/accounts/<int:account_id>', methods=['PUT'])
@jwt_required()
@admin_required()
def update_bank_account(account_id):
    """API: تحديث بيانات حساب بنكي"""
    account = BankAccount.query.get_or_404(account_id)
    data = request.get_json()
    
    allowed_fields = ['account_name', 'bank_name', 'iban', 'swift_code', 'currency_id', 'is_active', 'notes']
    for field in allowed_fields:
        if field in data and data[field] is not None:
            setattr(account, field, data[field])
    
    db.session.commit()
    return jsonify({'message': 'تم تحديث الحساب', 'account': account.to_dict()}), 200

@bank_bp.route('/api/accounts/<int:account_id>', methods=['DELETE'])
@jwt_required()
@admin_required()
def delete_bank_account(account_id):
    """API: حذف حساب بنكي"""
    account = BankAccount.query.get_or_404(account_id)
    db.session.delete(account)
    db.session.commit()
    return jsonify({'message': 'تم حذف الحساب'}), 200

# =====================================================
# API: الحركات البنكية (Bank Transactions)
# =====================================================

@bank_bp.route('/api/transactions', methods=['GET'])
@jwt_required()
def get_bank_transactions():
    """API: قائمة الحركات البنكية"""
    account_id = request.args.get('account_id', type=int)
    limit = request.args.get('limit', 100, type=int)
    
    query = BankTransaction.query
    if account_id:
        query = query.filter_by(bank_account_id=account_id)
    
    transactions = query.order_by(BankTransaction.id.desc()).limit(limit).all()
    return jsonify([t.to_dict() for t in transactions]), 200

@bank_bp.route('/api/transactions', methods=['POST'])
@jwt_required()
def create_bank_transaction():
    """API: إنشاء حركة بنكية (إيداع/سحب)"""
    data = request.get_json()
    user_id = get_jwt_identity()
    
    account = BankAccount.query.get(data.get('bank_account_id'))
    if not account:
        return jsonify({'error': 'الحساب البنكي غير موجود'}), 404
    
    transaction = BankTransaction(
        bank_account_id=data.get('bank_account_id'),
        transaction_number=BankTransaction.generate_number(),
        transaction_type=data.get('transaction_type'),
        amount=data.get('amount'),
        reference_number=data.get('reference_number'),
        transaction_date=datetime.strptime(data.get('transaction_date'), '%Y-%m-%d').date(),
        notes=data.get('notes'),
        created_by=user_id
    )
    
    # تحديث رصيد الحساب
    if transaction.transaction_type == 'deposit':
        account.current_balance += transaction.amount
    else:
        if account.current_balance < transaction.amount:
            return jsonify({'error': 'الرصيد غير كافٍ'}), 400
        account.current_balance -= transaction.amount
    
    db.session.add(transaction)
    db.session.commit()
    
    return jsonify({'message': 'تم تسجيل الحركة', 'transaction': transaction.to_dict(), 'balance': float(account.current_balance)}), 201

@bank_bp.route('/api/transactions/<int:transaction_id>/reconcile', methods=['POST'])
@jwt_required()
def reconcile_bank_transaction(transaction_id):
    """API: تسوية حركة بنكية مع كشف البنك"""
    transaction = BankTransaction.query.get_or_404(transaction_id)
    
    if transaction.is_reconciled:
        return jsonify({'error': 'الحركة مسوية بالفعل'}), 400
    
    transaction.is_reconciled = True
    transaction.reconciled_date = date.today()
    db.session.commit()
    
    return jsonify({'message': 'تم تسوية الحركة'}), 200

@bank_bp.route('/api/accounts/stats', methods=['GET'])
@jwt_required()
def get_bank_stats():
    """API: إحصائيات الحسابات البنكية"""
    accounts = BankAccount.query.all()
    total_balance = sum(float(a.current_balance) for a in accounts)
    active_accounts = sum(1 for a in accounts if a.is_active)
    
    return jsonify({
        'total_accounts': len(accounts),
        'active_accounts': active_accounts,
        'total_balance': total_balance,
        'accounts': [{'id': a.id, 'name': a.account_name, 'bank': a.bank_name, 'balance': float(a.current_balance)} for a in accounts]
    }), 200

# =====================================================
# API: العملات (لربطها بالحسابات البنكية)
# =====================================================

@bank_bp.route('/api/currencies', methods=['GET'])
@jwt_required()
def get_currencies_for_bank():
    """API: قائمة العملات للحسابات البنكية"""
    currencies = Currency.query.filter_by(is_active=True).all()
    return jsonify([c.to_dict() for c in currencies]), 200


# أضف هذه المسارات في routes/bank_routes.py

@bank_bp.route('/cash/withdraw')
def cash_withdraw_page():
    """صفحة سحب نقدي"""
    return render_template('bank/withdraw.html', active_page='bank')

@bank_bp.route('/cash/deposit')
def cash_deposit_page():
    """صفحة إيداع نقدي"""
    return render_template('bank/deposit.html', active_page='bank')

# إضافة API للسحب والإيداع
@bank_bp.route('/api/cash/withdraw', methods=['POST'])
@jwt_required()
def withdraw_cash():
    """API: سحب نقدي"""
    data = request.get_json()
    user_id = get_jwt_identity()
    
    active_register = CashRegister.query.filter_by(status='open').first()
    if not active_register:
        return jsonify({'error': 'لا يوجد صندوق مفتوح'}), 400
    
    amount = data.get('amount', 0)
    if active_register.current_balance < amount:
        return jsonify({'error': 'الرصيد غير كافٍ'}), 400
    
    movement = CashMovement(
        cash_register_id=active_register.id,
        movement_number=CashMovement.generate_number(),
        movement_type='out',
        amount=amount,
        reference_type='manual',
        notes=data.get('notes', 'سحب يدوي'),
        created_by=user_id,
        payment_method='cash'
    )
    
    active_register.current_balance -= amount
    db.session.add(movement)
    db.session.commit()
    
    return jsonify({'message': 'تم السحب بنجاح', 'balance': float(active_register.current_balance)}), 201

@bank_bp.route('/api/cash/deposit', methods=['POST'])
@jwt_required()
def deposit_cash():
    """API: إيداع نقدي"""
    data = request.get_json()
    user_id = get_jwt_identity()
    
    active_register = CashRegister.query.filter_by(status='open').first()
    if not active_register:
        return jsonify({'error': 'لا يوجد صندوق مفتوح'}), 400
    
    amount = data.get('amount', 0)
    
    movement = CashMovement(
        cash_register_id=active_register.id,
        movement_number=CashMovement.generate_number(),
        movement_type='in',
        amount=amount,
        reference_type='manual',
        notes=data.get('notes', 'إيداع يدوي'),
        created_by=user_id,
        payment_method='cash'
    )
    
    active_register.current_balance += amount
    db.session.add(movement)
    db.session.commit()
    
    return jsonify({'message': 'تم الإيداع بنجاح', 'balance': float(active_register.current_balance)}), 201