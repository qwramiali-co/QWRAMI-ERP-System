# routes/suppliers_routes.py - مسارات إدارة الموردين (مصحح)
from flask import Blueprint, render_template, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from databases.models import db, Supplier, User
from datetime import datetime
from functools import wraps

suppliers_bp = Blueprint('suppliers', __name__, url_prefix='/suppliers')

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
# صفحات HTML
# =====================================================
@suppliers_bp.route('/')
def suppliers_page():
    """صفحة قائمة الموردين"""
    return render_template('people/suppliers.html', active_page='suppliers')

@suppliers_bp.route('/add')
def supplier_add_page():
    """صفحة إضافة مورد جديد"""
    return render_template('people/supplier_form.html', active_page='suppliers', supplier=None)

@suppliers_bp.route('/edit/<int:id>')
def supplier_edit_page(id):
    """صفحة تعديل مورد"""
    return render_template('people/supplier_form.html', active_page='suppliers', supplier_id=id)

# =====================================================
# API
# =====================================================
@suppliers_bp.route('/api/list', methods=['GET'])
@jwt_required()
def get_suppliers():
    suppliers = Supplier.query.order_by(Supplier.name).all()
    return jsonify([s.to_dict() for s in suppliers]), 200

@suppliers_bp.route('/api/<int:supplier_id>', methods=['GET'])
@jwt_required()
def get_supplier(supplier_id):
    supplier = Supplier.query.get_or_404(supplier_id)
    return jsonify(supplier.to_dict()), 200

@suppliers_bp.route('/api/create', methods=['POST'])
@jwt_required()
def create_supplier():
    """API: إنشاء مورد جديد"""
    try:
        data = request.get_json()
        print(f"[DEBUG] بيانات المورد المستلمة: {data}")
        
        # التحقق من البيانات المطلوبة
        if not data.get('supplier_code') or not data.get('name'):
            return jsonify({'error': 'كود المورد واسم المورد مطلوبان'}), 400
        
        # التحقق من وجود الكود
        existing = Supplier.query.filter_by(supplier_code=data['supplier_code']).first()
        if existing:
            return jsonify({'error': f'كود المورد {data["supplier_code"]} موجود مسبقاً'}), 400
        
        # إنشاء مورد جديد
        supplier = Supplier(
            supplier_code=data['supplier_code'],
            name=data['name'],
            contact_person=data.get('contact_person', ''),
            phone=data.get('phone', ''),
            mobile=data.get('mobile', ''),
            email=data.get('email', ''),
            address=data.get('address', ''),
            tax_number=data.get('tax_number', ''),
            payment_terms=data.get('payment_terms', 30),
            is_active=data.get('is_active', True)
        )
        
        db.session.add(supplier)
        db.session.commit()
        
        print(f"[DEBUG] تم إضافة المورد بنجاح: ID {supplier.id}")
        return jsonify({
            'message': 'تم إضافة المورد بنجاح',
            'supplier': supplier.to_dict()
        }), 201
        
    except Exception as e:
        print(f"[ERROR] خطأ في إضافة المورد: {str(e)}")
        db.session.rollback()
        return jsonify({'error': f'حدث خطأ: {str(e)}'}), 500

@suppliers_bp.route('/api/<int:supplier_id>', methods=['PUT'])
@jwt_required()
def update_supplier(supplier_id):
    try:
        supplier = Supplier.query.get_or_404(supplier_id)
        data = request.get_json()
        
        allowed_fields = ['name', 'contact_person', 'phone', 'mobile', 'email', 
                         'address', 'tax_number', 'payment_terms', 'is_active']
        
        for field in allowed_fields:
            if field in data and data[field] is not None:
                setattr(supplier, field, data[field])
        
        db.session.commit()
        return jsonify({'message': 'تم تحديث المورد', 'supplier': supplier.to_dict()}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@suppliers_bp.route('/api/<int:supplier_id>', methods=['DELETE'])
@jwt_required()
@admin_required()
def delete_supplier(supplier_id):
    try:
        supplier = Supplier.query.get_or_404(supplier_id)
        db.session.delete(supplier)
        db.session.commit()
        return jsonify({'message': 'تم حذف المورد'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@suppliers_bp.route('/api/stats', methods=['GET'])
@jwt_required()
def get_suppliers_stats():
    total = Supplier.query.count()
    active = Supplier.query.filter_by(is_active=True).count()
    total_balance = db.session.query(db.func.sum(Supplier.current_balance)).scalar() or 0
    return jsonify({
        'total': total,
        'active': active,
        'inactive': total - active,
        'total_balance': float(total_balance)
    }), 200

# routes/suppliers_routes.py - أضف هذا المسار لاختبار الـ API

@suppliers_bp.route('/api/test', methods=['GET'])
@jwt_required()
def test_suppliers():
    """API اختبار للموردين"""
    suppliers = Supplier.query.all()
    return jsonify({
        'count': len(suppliers),
        'suppliers': [s.to_dict() for s in suppliers]
    }), 200