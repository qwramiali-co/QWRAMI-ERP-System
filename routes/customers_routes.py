# routes/customers_routes.py - مسارات إدارة العملاء
from flask import Blueprint, render_template, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from databases.models import db, Customer, User
from datetime import datetime
from functools import wraps

customers_bp = Blueprint('customers', __name__, url_prefix='/customers')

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

@customers_bp.route('/')
def customers_page():
    """صفحة قائمة العملاء"""
    return render_template('customers/customers.html', active_page='customers')

@customers_bp.route('/add')
def customer_add_page():
    """صفحة إضافة عميل جديد"""
    return render_template('customers/customer_form.html', active_page='customers', customer=None)

@customers_bp.route('/edit/<int:id>')
def customer_edit_page(id):
    """صفحة تعديل عميل"""
    return render_template('customers/customer_form.html', active_page='customers', customer_id=id)

# =====================================================
# API (Backend)
# =====================================================

@customers_bp.route('/api/list', methods=['GET'])
@jwt_required()
def get_customers():
    """API: قائمة العملاء"""
    customers = Customer.query.order_by(Customer.name).all()
    return jsonify([c.to_dict() for c in customers]), 200

@customers_bp.route('/api/<int:customer_id>', methods=['GET'])
@jwt_required()
def get_customer(customer_id):
    """API: بيانات عميل محدد"""
    customer = Customer.query.get_or_404(customer_id)
    return jsonify(customer.to_dict()), 200

@customers_bp.route('/api/create', methods=['POST'])
@jwt_required()
def create_customer():
    """API: إنشاء عميل جديد"""
    data = request.get_json()
    
    # التحقق من وجود الكود
    if Customer.query.filter_by(customer_code=data.get('customer_code')).first():
        return jsonify({'error': 'كود العميل موجود مسبقاً'}), 400
    
    customer = Customer(
        customer_code=data.get('customer_code'),
        name=data.get('name'),
        contact_person=data.get('contact_person'),
        phone=data.get('phone'),
        mobile=data.get('mobile'),
        email=data.get('email'),
        address=data.get('address'),
        tax_number=data.get('tax_number'),
        credit_limit=data.get('credit_limit', 0),
        is_active=data.get('is_active', True)
    )
    
    db.session.add(customer)
    db.session.commit()
    
    return jsonify({'message': 'تم إضافة العميل بنجاح', 'customer': customer.to_dict()}), 201

@customers_bp.route('/api/<int:customer_id>', methods=['PUT'])
@jwt_required()
def update_customer(customer_id):
    """API: تحديث بيانات عميل"""
    customer = Customer.query.get_or_404(customer_id)
    data = request.get_json()
    
    allowed_fields = ['name', 'contact_person', 'phone', 'mobile', 'email', 
                     'address', 'tax_number', 'credit_limit', 'is_active']
    for field in allowed_fields:
        if field in data and data[field] is not None:
            setattr(customer, field, data[field])
    
    db.session.commit()
    return jsonify({'message': 'تم تحديث العميل', 'customer': customer.to_dict()}), 200

@customers_bp.route('/api/<int:customer_id>', methods=['DELETE'])
@jwt_required()
@admin_required()
def delete_customer(customer_id):
    """API: حذف عميل"""
    customer = Customer.query.get_or_404(customer_id)
    db.session.delete(customer)
    db.session.commit()
    return jsonify({'message': 'تم حذف العميل'}), 200

@customers_bp.route('/api/stats', methods=['GET'])
@jwt_required()
def get_customers_stats():
    """API: إحصائيات العملاء"""
    total = Customer.query.count()
    active = Customer.query.filter_by(is_active=True).count()
    total_balance = db.session.query(db.func.sum(Customer.current_balance)).scalar() or 0
    
    return jsonify({
        'total': total,
        'active': active,
        'inactive': total - active,
        'total_balance': float(total_balance)
    }), 200