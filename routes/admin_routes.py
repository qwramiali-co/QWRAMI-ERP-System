# routes/admin_routes.py - مسارات الإدارة (السنوات المالية، الإعدادات، العملات)
from flask import Blueprint, render_template, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from databases.models import db, FiscalYear, SystemSetting, Currency, JournalEntry, User
from datetime import datetime, date
from functools import wraps
import json

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

# دالة للتحقق من صلاحيات مدير النظام
def admin_required():
    def decorator(f):
        @wraps(f)
        @jwt_required()
        def decorated(*args, **kwargs):
            user_id = get_jwt_identity()
            user = User.query.get(user_id)
            if not user or not user.role or user.role.name != 'مدير النظام':
                return jsonify({'error': 'غير مصرح بالوصول - هذه الصفحة مخصصة للمدير فقط'}), 403
            return f(*args, **kwargs)
        return decorated
    return decorator

# =====================================================
# صفحات HTML (Frontend) - تم إزالة @jwt_required() من الصفحات
# =====================================================

@admin_bp.route('/fiscal-years')
def fiscal_years_page():
    """صفحة السنوات المالية"""
    return render_template('admin/fiscal_years.html', active_page='admin')

@admin_bp.route('/system-settings')
def system_settings_page():
    """صفحة إعدادات النظام"""
    return render_template('admin/system_settings.html', active_page='admin')

@admin_bp.route('/currencies')
def currencies_page():
    """صفحة إدارة العملات"""
    return render_template('admin/currencies.html', active_page='admin')

# =====================================================
# API: السنوات المالية (Fiscal Years)
# =====================================================

@admin_bp.route('/api/fiscal-years', methods=['GET'])
@jwt_required()
def get_fiscal_years():
    """API: قائمة السنوات المالية"""
    years = FiscalYear.query.order_by(FiscalYear.start_date.desc()).all()
    return jsonify([y.to_dict() for y in years]), 200

@admin_bp.route('/api/fiscal-years/current', methods=['GET'])
@jwt_required()
def get_current_fiscal_year():
    """API: السنة المالية الحالية"""
    current = FiscalYear.query.filter_by(is_current=True).first()
    if current:
        return jsonify(current.to_dict()), 200
    return jsonify({'error': 'لا توجد سنة مالية حالية'}), 404

@admin_bp.route('/api/fiscal-years', methods=['POST'])
@jwt_required()
@admin_required()
def create_fiscal_year():
    """API: إنشاء سنة مالية جديدة"""
    data = request.get_json()
    user_id = get_jwt_identity()
    
    # التحقق من وجود البيانات
    if not data.get('name') or not data.get('start_date') or not data.get('end_date'):
        return jsonify({'error': 'يرجى إدخال جميع البيانات المطلوبة'}), 400
    
    # التحقق من عدم تداخل التواريخ
    start_date = datetime.strptime(data.get('start_date'), '%Y-%m-%d').date()
    end_date = datetime.strptime(data.get('end_date'), '%Y-%m-%d').date()
    
    if start_date >= end_date:
        return jsonify({'error': 'تاريخ البداية يجب أن يكون قبل تاريخ النهاية'}), 400
    
    overlapping = FiscalYear.query.filter(
        db.or_(
            db.and_(FiscalYear.start_date <= start_date, FiscalYear.end_date >= start_date),
            db.and_(FiscalYear.start_date <= end_date, FiscalYear.end_date >= end_date),
            db.and_(FiscalYear.start_date >= start_date, FiscalYear.end_date <= end_date)
        )
    ).first()
    
    if overlapping:
        return jsonify({'error': 'هناك تداخل في التواريخ مع سنة مالية أخرى'}), 400
    
    fiscal_year = FiscalYear(
        name=data.get('name'),
        start_date=start_date,
        end_date=end_date,
        is_current=data.get('is_current', False),
        status=data.get('status', 'pending'),
        created_by=user_id
    )
    
    # إذا كانت هذه السنة هي السنة الحالية، قم بإلغاء تحديد السنة الحالية الأخرى
    if fiscal_year.is_current:
        FiscalYear.query.update({FiscalYear.is_current: False})
    
    db.session.add(fiscal_year)
    db.session.commit()
    
    return jsonify({'message': 'تم إضافة السنة المالية', 'fiscal_year': fiscal_year.to_dict()}), 201

@admin_bp.route('/api/fiscal-years/<int:year_id>', methods=['PUT'])
@jwt_required()
@admin_required()
def update_fiscal_year(year_id):
    """API: تحديث سنة مالية"""
    fiscal_year = FiscalYear.query.get_or_404(year_id)
    data = request.get_json()
    
    if 'name' in data and data['name']:
        fiscal_year.name = data['name']
    if 'is_current' in data and data['is_current']:
        FiscalYear.query.update({FiscalYear.is_current: False})
        fiscal_year.is_current = True
    if 'status' in data and data['status']:
        fiscal_year.status = data['status']
    if 'start_date' in data and data['start_date']:
        fiscal_year.start_date = datetime.strptime(data['start_date'], '%Y-%m-%d').date()
    if 'end_date' in data and data['end_date']:
        fiscal_year.end_date = datetime.strptime(data['end_date'], '%Y-%m-%d').date()
    
    db.session.commit()
    return jsonify({'message': 'تم تحديث السنة المالية', 'fiscal_year': fiscal_year.to_dict()}), 200

@admin_bp.route('/api/fiscal-years/<int:year_id>/close', methods=['POST'])
@jwt_required()
@admin_required()
def close_fiscal_year(year_id):
    """API: إغلاق سنة مالية وإنشاء قيود الإقفال"""
    fiscal_year = FiscalYear.query.get_or_404(year_id)
    
    if fiscal_year.status == 'closed':
        return jsonify({'error': 'السنة المالية مغلقة بالفعل'}), 400
    
    # هنا يمكن إضافة منطق إنشاء قيود الإقفال المحاسبية
    # حساب الأرباح المحتجزة ونقل أرصدة الإيرادات والمصروفات
    
    fiscal_year.status = 'closed'
    db.session.commit()
    
    return jsonify({'message': 'تم إغلاق السنة المالية بنجاح'}), 200

@admin_bp.route('/api/fiscal-years/<int:year_id>', methods=['DELETE'])
@jwt_required()
@admin_required()
def delete_fiscal_year(year_id):
    """API: حذف سنة مالية"""
    fiscal_year = FiscalYear.query.get_or_404(year_id)
    if fiscal_year.status == 'closed':
        return jsonify({'error': 'لا يمكن حذف سنة مالية مغلقة'}), 400
    db.session.delete(fiscal_year)
    db.session.commit()
    return jsonify({'message': 'تم حذف السنة المالية'}), 200

# =====================================================
# API: إعدادات النظام (System Settings)
# =====================================================

@admin_bp.route('/api/settings', methods=['GET'])
@jwt_required()
def get_settings():
    """API: قائمة إعدادات النظام"""
    settings = SystemSetting.query.all()
    result = {}
    for s in settings:
        result[s.setting_key] = s.to_dict()
    return jsonify(result), 200

@admin_bp.route('/api/settings/<string:key>', methods=['GET'])
@jwt_required()
def get_setting(key):
    """API: الحصول على إعداد محدد"""
    setting = SystemSetting.query.filter_by(setting_key=key).first()
    if not setting:
        return jsonify({'error': 'الإعداد غير موجود'}), 404
    return jsonify(setting.to_dict()), 200

@admin_bp.route('/api/settings', methods=['POST'])
@jwt_required()
@admin_required()
def update_settings():
    """API: تحديث إعدادات النظام (متعددة)"""
    data = request.get_json()
    user_id = get_jwt_identity()
    
    for key, value in data.items():
        setting = SystemSetting.query.filter_by(setting_key=key).first()
        if setting:
            # تحويل القيمة حسب النوع
            if setting.setting_type == 'boolean':
                setting.setting_value = str(value).lower()
            elif setting.setting_type == 'json':
                setting.setting_value = json.dumps(value)
            else:
                setting.setting_value = str(value)
            setting.updated_by = user_id
        else:
            # إنشاء إعداد جديد إذا لم يكن موجوداً
            setting = SystemSetting(
                setting_key=key,
                setting_value=str(value),
                setting_type='text',
                group='general',
                updated_by=user_id
            )
            db.session.add(setting)
    
    db.session.commit()
    return jsonify({'message': 'تم تحديث الإعدادات بنجاح'}), 200

@admin_bp.route('/api/settings/initialize', methods=['POST'])
@jwt_required()
@admin_required()
def initialize_settings():
    """API: تهيئة إعدادات النظام الافتراضية"""
    user_id = get_jwt_identity()
    
    default_settings = [
        {'key': 'company_name', 'value': 'شركة القورمي للمحاسبة', 'type': 'text', 'group': 'general', 'description': 'اسم الشركة'},
        {'key': 'company_logo', 'value': '', 'type': 'image', 'group': 'general', 'description': 'شعار الشركة'},
        {'key': 'company_address', 'value': '', 'type': 'text', 'group': 'general', 'description': 'عنوان الشركة'},
        {'key': 'company_phone', 'value': '', 'type': 'text', 'group': 'general', 'description': 'رقم هاتف الشركة'},
        {'key': 'company_email', 'value': '', 'type': 'text', 'group': 'general', 'description': 'البريد الإلكتروني للشركة'},
        {'key': 'company_tax_number', 'value': '', 'type': 'text', 'group': 'general', 'description': 'الرقم الضريبي'},
        {'key': 'default_currency', 'value': 'SAR', 'type': 'text', 'group': 'general', 'description': 'العملة الافتراضية'},
        {'key': 'tax_rate', 'value': '15.00', 'type': 'number', 'group': 'invoice', 'description': 'نسبة الضريبة المضافة'},
        {'key': 'invoice_prefix', 'value': 'INV-', 'type': 'text', 'group': 'invoice', 'description': 'بادئة رقم الفاتورة'},
        {'key': 'purchase_prefix', 'value': 'PO-', 'type': 'text', 'group': 'invoice', 'description': 'بادئة رقم أمر الشراء'},
        {'key': 'system_language', 'value': 'ar', 'type': 'text', 'group': 'general', 'description': 'لغة النظام'},
        {'key': 'date_format', 'value': 'YYYY-MM-DD', 'type': 'text', 'group': 'general', 'description': 'تنسيق التاريخ'},
        {'key': 'notify_low_stock', 'value': 'true', 'type': 'boolean', 'group': 'notification', 'description': 'تنبيه عند انخفاض المخزون'},
        {'key': 'auto_backup', 'value': 'false', 'type': 'boolean', 'group': 'security', 'description': 'النسخ الاحتياطي التلقائي'},
        {'key': 'session_timeout', 'value': '60', 'type': 'number', 'group': 'security', 'description': 'مدة جلسة العمل (دقائق)'},
    ]
    
    for setting in default_settings:
        existing = SystemSetting.query.filter_by(setting_key=setting['key']).first()
        if not existing:
            new_setting = SystemSetting(
                setting_key=setting['key'],
                setting_value=setting['value'],
                setting_type=setting['type'],
                group=setting['group'],
                description=setting['description'],
                updated_by=user_id
            )
            db.session.add(new_setting)
    
    db.session.commit()
    return jsonify({'message': 'تم تهيئة الإعدادات الافتراضية'}), 201

# =====================================================
# API: العملات (Currencies)
# =====================================================

@admin_bp.route('/api/currencies', methods=['GET'])
@jwt_required()
def get_currencies():
    """API: قائمة العملات"""
    currencies = Currency.query.all()
    return jsonify([c.to_dict() for c in currencies]), 200

@admin_bp.route('/api/currencies/active', methods=['GET'])
@jwt_required()
def get_active_currencies():
    """API: قائمة العملات النشطة"""
    currencies = Currency.query.filter_by(is_active=True).all()
    return jsonify([c.to_dict() for c in currencies]), 200

@admin_bp.route('/api/currencies/base', methods=['GET'])
@jwt_required()
def get_base_currency():
    """API: العملة الأساسية"""
    base = Currency.query.filter_by(is_base=True).first()
    if base:
        return jsonify(base.to_dict()), 200
    return jsonify({'error': 'لا توجد عملة أساسية'}), 404

@admin_bp.route('/api/currencies', methods=['POST'])
@jwt_required()
@admin_required()
def create_currency():
    """API: إنشاء عملة جديدة"""
    data = request.get_json()
    user_id = get_jwt_identity()
    
    # التحقق من وجود البيانات
    if not data.get('code') or not data.get('name'):
        return jsonify({'error': 'يرجى إدخال رمز واسم العملة'}), 400
    
    # التحقق من وجود العملة
    if Currency.query.filter_by(code=data.get('code').upper()).first():
        return jsonify({'error': 'رمز العملة موجود مسبقاً'}), 400
    
    currency = Currency(
        code=data.get('code').upper(),
        name=data.get('name'),
        name_ar=data.get('name_ar'),
        symbol=data.get('symbol'),
        symbol_ar=data.get('symbol_ar'),
        exchange_rate=float(data.get('exchange_rate', 1.0)),
        is_base=data.get('is_base', False),
        is_active=data.get('is_active', True),
        decimal_places=data.get('decimal_places', 2),
        updated_by=user_id
    )
    
    # إذا كانت هذه هي العملة الأساسية
    if currency.is_base:
        Currency.query.update({Currency.is_base: False})
    
    db.session.add(currency)
    db.session.commit()
    
    return jsonify({'message': 'تم إضافة العملة', 'currency': currency.to_dict()}), 201

@admin_bp.route('/api/currencies/<int:currency_id>', methods=['PUT'])
@jwt_required()
@admin_required()
def update_currency(currency_id):
    """API: تحديث عملة"""
    currency = Currency.query.get_or_404(currency_id)
    data = request.get_json()
    user_id = get_jwt_identity()
    
    allowed_fields = ['name', 'name_ar', 'symbol', 'symbol_ar', 'exchange_rate', 'is_active', 'decimal_places']
    for field in allowed_fields:
        if field in data and data[field] is not None:
            setattr(currency, field, data[field])
    
    if 'is_base' in data and data['is_base']:
        Currency.query.update({Currency.is_base: False})
        currency.is_base = True
    
    currency.updated_by = user_id
    db.session.commit()
    
    return jsonify({'message': 'تم تحديث العملة', 'currency': currency.to_dict()}), 200

@admin_bp.route('/api/currencies/<int:currency_id>', methods=['DELETE'])
@jwt_required()
@admin_required()
def delete_currency(currency_id):
    """API: حذف عملة"""
    currency = Currency.query.get_or_404(currency_id)
    if currency.is_base:
        return jsonify({'error': 'لا يمكن حذف العملة الأساسية'}), 400
    db.session.delete(currency)
    db.session.commit()
    return jsonify({'message': 'تم حذف العملة'}), 200

@admin_bp.route('/api/currencies/update-rates', methods=['POST'])
@jwt_required()
@admin_required()
def update_exchange_rates():
    """API: تحديث أسعار الصرف (يدوياً أو من API خارجي)"""
    data = request.get_json()
    user_id = get_jwt_identity()
    
    rates = data.get('rates', {})
    for code, rate in rates.items():
        currency = Currency.query.filter_by(code=code).first()
        if currency and not currency.is_base:
            currency.exchange_rate = rate
            currency.updated_by = user_id
    
    db.session.commit()
    return jsonify({'message': 'تم تحديث أسعار الصرف'}), 200

# =====================================================
# API: معلومات النظام
# =====================================================

@admin_bp.route('/api/info', methods=['GET'])
@jwt_required()
@admin_required()
def get_system_info():
    """API: معلومات النظام والإصدار"""
    return jsonify({
        'app_name': 'القورمي للمحاسبة - SAFI ERP',
        'version': '2.0.0',
        'release_date': '2024-01-01',
        'database': 'SQLite / MySQL Ready',
        'supported_modules': [
            'المبيعات', 'المشتريات', 'المخزون', 'الحسابات', 
            'العملاء', 'الموردين', 'الموظفين', 'التقارير'
        ]
    }), 200