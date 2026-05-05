# routes/auth_routes.py - مسارات المصادقة (مصحح)
from flask import Blueprint, render_template, jsonify, request
from flask_jwt_extended import jwt_required, create_access_token, get_jwt_identity
from datetime import datetime, timedelta
from databases.models import db, User
import traceback

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/login', methods=['GET'])
def login_page():
    """صفحة تسجيل الدخول"""
    return render_template('login.html')

@auth_bp.route('/api/login', methods=['POST'])
def login():
    """API: تسجيل الدخول"""
    try:
        data = request.get_json()
        print(f"[DEBUG] محاولة تسجيل دخول: {data.get('username')}")
        
        username = data.get('username')
        password = data.get('password')
        
        if not username or not password:
            return jsonify({'error': 'يرجى إدخال اسم المستخدم وكلمة المرور'}), 400
        
        # البحث عن المستخدم
        user = User.query.filter_by(username=username).first()
        print(f"[DEBUG] المستخدم موجود: {user is not None}")
        
        if not user:
            return jsonify({'error': 'اسم المستخدم غير موجود'}), 401
        
        # التحقق من كلمة المرور
        password_valid = user.check_password(password)
        print(f"[DEBUG] كلمة المرور صحيحة: {password_valid}")
        
        if not password_valid:
            return jsonify({'error': 'كلمة المرور غير صحيحة'}), 401
        
        if not user.is_active:
            return jsonify({'error': 'الحساب غير نشط'}), 401
        
        # تحديث آخر تسجيل دخول
        user.last_login = datetime.utcnow()
        db.session.commit()
        
        # إنشاء توكن الوصول
        access_token = create_access_token(identity=user.id, expires_delta=timedelta(hours=24))
        
        return jsonify({
            'status': 'success',
            'message': f'مرحباً {user.full_name}',
            'access_token': access_token,
            'user': user.to_dict()
        }), 200
        
    except Exception as e:
        print(f"[ERROR] خطأ في تسجيل الدخول: {str(e)}")
        traceback.print_exc()
        return jsonify({'error': f'حدث خطأ في الخادم: {str(e)}'}), 500

@auth_bp.route('/api/me', methods=['GET'])
@jwt_required()
def get_current_user():
    """API: معلومات المستخدم الحالي"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        if not user:
            return jsonify({'error': 'المستخدم غير موجود'}), 404
        return jsonify(user.to_dict()), 200
    except Exception as e:
        print(f"[ERROR] خطأ في جلب المستخدم: {str(e)}")
        return jsonify({'error': str(e)}), 500

@auth_bp.route('/api/logout', methods=['POST'])
@jwt_required()
def logout():
    """API: تسجيل الخروج"""
    return jsonify({'message': 'تم تسجيل الخروج'}), 200