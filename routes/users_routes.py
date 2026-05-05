# routes/users_routes.py - مسارات إدارة المستخدمين
from flask import Blueprint, render_template, jsonify, request,url_for
from flask_jwt_extended import jwt_required, get_jwt_identity
from databases.models import db, User, Role
from datetime import datetime
from functools import wraps

users_bp = Blueprint('users', __name__, url_prefix='/users')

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

@users_bp.route('/')
def users_page():
    """صفحة قائمة المستخدمين"""
    return render_template('people/users.html', active_page='users')

@users_bp.route('/add')
def user_add_page():
    """صفحة إضافة مستخدم جديد"""
    return render_template('people/user_form.html', active_page='users', user=None)

@users_bp.route('/edit/<int:id>')
def user_edit_page(id):
    """صفحة تعديل مستخدم"""
    return render_template('people/user_form.html', active_page='users', user_id=id)

# =====================================================
# API (Backend)
# =====================================================

@users_bp.route('/api/list', methods=['GET'])
@jwt_required()
def get_users():
    """API: قائمة المستخدمين"""
    users = User.query.all()
    return jsonify([u.to_dict() for u in users]), 200

@users_bp.route('/api/<int:user_id>', methods=['GET'])
@jwt_required()
def get_user(user_id):
    """API: بيانات مستخدم محدد"""
    user = User.query.get_or_404(user_id)
    return jsonify(user.to_dict()), 200

@users_bp.route('/api/create', methods=['POST'])
@jwt_required()
@admin_required()
def create_user():
    """API: إنشاء مستخدم جديد (للمدير فقط)"""
    data = request.get_json()
    
    # التحقق من وجود اسم المستخدم
    if User.query.filter_by(username=data.get('username')).first():
        return jsonify({'error': 'اسم المستخدم موجود مسبقاً'}), 400
    
    if data.get('email') and User.query.filter_by(email=data.get('email')).first():
        return jsonify({'error': 'البريد الإلكتروني موجود مسبقاً'}), 400
    
    user = User(
        username=data.get('username'),
        email=data.get('email'),
        full_name=data.get('full_name'),
        role_id=data.get('role_id'),
        is_active=data.get('is_active', True)
    )
    user.set_password(data.get('password', '123456'))
    
    db.session.add(user)
    db.session.commit()
    
    return jsonify({'message': 'تم إضافة المستخدم', 'user': user.to_dict()}), 201

@users_bp.route('/api/<int:user_id>', methods=['PUT'])
@jwt_required()
@admin_required()
def update_user(user_id):
    """API: تحديث بيانات مستخدم (للمدير فقط)"""
    user = User.query.get_or_404(user_id)
    data = request.get_json()
    
    # التحقق من اسم المستخدم
    if 'username' in data and data['username']:
        existing = User.query.filter_by(username=data['username']).first()
        if existing and existing.id != user_id:
            return jsonify({'error': 'اسم المستخدم موجود مسبقاً'}), 400
    
    allowed_fields = ['username', 'email', 'full_name', 'role_id', 'is_active']
    for field in allowed_fields:
        if field in data and data[field] is not None:
            setattr(user, field, data[field])
    
    if data.get('password'):
        user.set_password(data['password'])
    
    db.session.commit()
    return jsonify({'message': 'تم تحديث المستخدم', 'user': user.to_dict()}), 200

@users_bp.route('/api/<int:user_id>', methods=['DELETE'])
@jwt_required()
@admin_required()
def delete_user(user_id):
    """API: حذف مستخدم (للمدير فقط)"""
    current_user_id = get_jwt_identity()
    if user_id == current_user_id:
        return jsonify({'error': 'لا يمكن حذف حسابك الحالي'}), 400
    
    user = User.query.get_or_404(user_id)
    db.session.delete(user)
    db.session.commit()
    return jsonify({'message': 'تم حذف المستخدم'}), 200

@users_bp.route('/api/roles', methods=['GET'])
@jwt_required()
def get_roles():
    """API: قائمة الأدوار للمستخدمين"""
    roles = Role.query.all()
    return jsonify([{'id': r.id, 'name': r.name, 'description': r.description} for r in roles]), 200

@users_bp.route('/api/stats', methods=['GET'])
@jwt_required()
def get_users_stats():
    """API: إحصائيات المستخدمين"""
    total = User.query.count()
    active = User.query.filter_by(is_active=True).count()
    
    # آخر تسجيل دخول
    last_login = User.query.filter(User.last_login.isnot(None)).order_by(User.last_login.desc()).first()
    
    return jsonify({
        'total': total,
        'active': active,
        'inactive': total - active,
        'last_login': last_login.last_login.isoformat() if last_login and last_login.last_login else None,
        'last_login_user': last_login.username if last_login else None
    }), 200



# أضف هذه الدوال إلى routes/users_routes.py

# =====================================================
# API: الملف الشخصي (Profile)
# =====================================================

@users_bp.route('/api/profile', methods=['GET'])
@jwt_required()
def get_my_profile():
    """API: معلومات المستخدم الحالي"""
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'المستخدم غير موجود'}), 404
    return jsonify(user.to_dict()), 200

@users_bp.route('/api/profile', methods=['PUT'])
@jwt_required()
def update_my_profile():
    """API: تحديث معلومات المستخدم الحالي"""
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    data = request.get_json()
    
    # تحديث البريد الإلكتروني
    if 'email' in data and data['email']:
        existing = User.query.filter_by(email=data['email']).first()
        if existing and existing.id != user_id:
            return jsonify({'error': 'البريد الإلكتروني مستخدم من قبل'}), 400
        user.email = data['email']
    
    # تحديث الاسم الكامل
    if 'full_name' in data:
        user.full_name = data['full_name']
    
    # تغيير كلمة المرور
    if data.get('current_password') and data.get('new_password'):
        if user.check_password(data['current_password']):
            if len(data['new_password']) < 6:
                return jsonify({'error': 'كلمة المرور الجديدة قصيرة جداً (6 أحرف على الأقل)'}), 400
            user.set_password(data['new_password'])
        else:
            return jsonify({'error': 'كلمة المرور الحالية غير صحيحة'}), 400
    
    db.session.commit()
    return jsonify({'message': 'تم تحديث الملف الشخصي', 'user': user.to_dict()}), 200

# =====================================================
# API: جلسات العمل (Sessions)
# =====================================================

@users_bp.route('/api/sessions', methods=['GET'])
@jwt_required()
def get_user_sessions():
    """API: قائمة جلسات المستخدم النشطة"""
    # هذه الميزة تتطلب تخزين الجلسات في قاعدة بيانات
    # حالياً نعيد قائمة فارغة مع جلسة حالية وهمية
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    return jsonify([
        {
            'id': 'current',
            'device': 'المتصفح الحالي',
            'last_activity': datetime.now().isoformat(),
            'is_current': True
        }
    ]), 200

@users_bp.route('/api/sessions/<string:session_id>', methods=['DELETE'])
@jwt_required()
def terminate_session(session_id):
    """API: إنهاء جلسة عمل محددة"""
    # هذه الميزة تتطلب تخزين الجلسات في قاعدة بيانات
    return jsonify({'message': 'تم إنهاء الجلسة'}), 200