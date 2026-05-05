# routes/inventory_routes.py - مسارات إدارة المخزون
from flask import Blueprint, render_template, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from databases.models import db, Product, Warehouse, InventoryCount, InventoryCountDetail, InventoryMovement, User
from datetime import datetime,timedelta
from functools import wraps
from sqlalchemy import func

inventory_bp = Blueprint('inventory', __name__, url_prefix='/inventory')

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

@inventory_bp.route('/count')
def inventory_count_page():
    """صفحة جرد المخزون"""
    return render_template('inventory/count.html', active_page='inventory')

@inventory_bp.route('/movements')
def inventory_movements_page():
    """صفحة حركات المخزون"""
    return render_template('inventory/movements.html', active_page='inventory')

@inventory_bp.route('/warehouses')
def warehouses_page():
    """صفحة إدارة المخازن"""
    return render_template('inventory/warehouses.html', active_page='inventory')

# =====================================================
# API: المخازن (Warehouses)
# =====================================================

@inventory_bp.route('/api/warehouses', methods=['GET'])
@jwt_required()
def get_warehouses():
    """API: قائمة المخازن"""
    warehouses = Warehouse.query.all()
    return jsonify([w.to_dict() for w in warehouses]), 200

@inventory_bp.route('/api/warehouses/<int:warehouse_id>', methods=['GET'])
@jwt_required()
def get_warehouse(warehouse_id):
    """API: بيانات مخزن محدد"""
    warehouse = Warehouse.query.get_or_404(warehouse_id)
    return jsonify(warehouse.to_dict()), 200

@inventory_bp.route('/api/warehouses', methods=['POST'])
@jwt_required()
def create_warehouse():
    """API: إنشاء مخزن جديد"""
    data = request.get_json()
    
    warehouse = Warehouse(
        code=data.get('code') or Warehouse.generate_code(),
        name=data['name'],
        location=data.get('location'),
        manager_id=data.get('manager_id'),
        phone=data.get('phone'),
        email=data.get('email'),
        notes=data.get('notes')
    )
    
    db.session.add(warehouse)
    db.session.commit()
    
    return jsonify({'message': 'تم إضافة المخزن بنجاح', 'warehouse': warehouse.to_dict()}), 201

@inventory_bp.route('/api/warehouses/<int:warehouse_id>', methods=['PUT'])
@jwt_required()
def update_warehouse(warehouse_id):
    """API: تحديث بيانات مخزن"""
    warehouse = Warehouse.query.get_or_404(warehouse_id)
    data = request.get_json()
    
    allowed_fields = ['name', 'location', 'manager_id', 'phone', 'email', 'is_active', 'notes']
    for field in allowed_fields:
        if field in data and data[field] is not None:
            setattr(warehouse, field, data[field])
    
    db.session.commit()
    return jsonify({'message': 'تم تحديث المخزن', 'warehouse': warehouse.to_dict()}), 200

@inventory_bp.route('/api/warehouses/<int:warehouse_id>', methods=['DELETE'])
@jwt_required()
@admin_required()
def delete_warehouse(warehouse_id):
    """API: حذف مخزن"""
    warehouse = Warehouse.query.get_or_404(warehouse_id)
    db.session.delete(warehouse)
    db.session.commit()
    return jsonify({'message': 'تم حذف المخزن'}), 200

# =====================================================
# API: جرد المخزون
# =====================================================

@inventory_bp.route('/api/counts', methods=['GET'])
@jwt_required()
def get_inventory_counts():
    """API: قائمة جرد المخزون"""
    counts = InventoryCount.query.order_by(InventoryCount.id.desc()).all()
    return jsonify([c.to_dict() for c in counts]), 200

@inventory_bp.route('/api/counts/<int:count_id>', methods=['GET'])
@jwt_required()
def get_inventory_count(count_id):
    """API: بيانات جرد محدد"""
    count = InventoryCount.query.get_or_404(count_id)
    return jsonify(count.to_dict()), 200

@inventory_bp.route('/api/counts', methods=['POST'])
@jwt_required()
def create_inventory_count():
    """API: إنشاء جرد جديد"""
    data = request.get_json()
    user_id = get_jwt_identity()
    
    inventory_count = InventoryCount(
        count_number=InventoryCount.generate_code(),
        warehouse_id=data.get('warehouse_id'),
        count_date=datetime.strptime(data.get('count_date'), '%Y-%m-%d').date(),
        status='draft',
        notes=data.get('notes', ''),
        created_by=user_id
    )
    
    db.session.add(inventory_count)
    db.session.flush()
    
    # إضافة جميع المنتجات في المخزن إلى تفاصيل الجرد
    products = Product.query.all()
    for product in products:
        detail = InventoryCountDetail(
            inventory_count_id=inventory_count.id,
            product_id=product.id,
            expected_quantity=product.current_stock,
            actual_quantity=product.current_stock,
            difference=0
        )
        db.session.add(detail)
    
    db.session.commit()
    
    return jsonify({'message': 'تم إنشاء الجرد', 'count': inventory_count.to_dict()}), 201

@inventory_bp.route('/api/counts/<int:count_id>/update', methods=['POST'])
@jwt_required()
def update_count_details(count_id):
    """API: تحديث كميات الجرد"""
    data = request.get_json()
    
    for item in data.get('items', []):
        detail = InventoryCountDetail.query.get(item.get('id'))
        if detail and detail.inventory_count_id == count_id:
            detail.actual_quantity = item.get('actual_quantity', 0)
            detail.difference = detail.actual_quantity - detail.expected_quantity
            detail.notes = item.get('notes', '')
    
    db.session.commit()
    
    return jsonify({'message': 'تم تحديث الجرد'}), 200

@inventory_bp.route('/api/counts/<int:count_id>/complete', methods=['POST'])
@jwt_required()
def complete_inventory_count(count_id):
    """API: اعتماد الجرد وتطبيق التسوية على المخزون"""
    inventory_count = InventoryCount.query.get_or_404(count_id)
    user_id = get_jwt_identity()
    
    if inventory_count.status != 'draft':
        return jsonify({'error': 'لا يمكن اعتماد جرد تمت معالجته بالفعل'}), 400
    
    # تطبيق التسوية على المخزون
    for detail in inventory_count.details:
        if detail.difference != 0:
            product = Product.query.get(detail.product_id)
            old_quantity = product.current_stock
            
            # تحديث المخزون
            product.current_stock = detail.actual_quantity
            
            # تسجيل حركة المخزون
            movement = InventoryMovement(
                product_id=detail.product_id,
                warehouse_id=inventory_count.warehouse_id,
                movement_type='adjustment',
                quantity=abs(detail.difference),
                unit_price=product.purchase_price,
                total_amount=abs(detail.difference) * product.purchase_price,
                reference_type='inventory_count',
                reference_id=inventory_count.id,
                reference_number=inventory_count.count_number,
                before_quantity=old_quantity,
                after_quantity=detail.actual_quantity,
                notes=f'تسوية جرد - الفرق: {detail.difference}',
                created_by=user_id
            )
            db.session.add(movement)
    
    inventory_count.status = 'completed'
    inventory_count.completed_at = datetime.utcnow()
    db.session.commit()
    
    return jsonify({'message': 'تم اعتماد الجرد وتحديث المخزون'}), 200

# =====================================================
# API: حركات المخزون
# =====================================================

@inventory_bp.route('/api/movements', methods=['GET'])
@jwt_required()
def get_inventory_movements():
    """API: قائمة حركات المخزون"""
    limit = request.args.get('limit', 100, type=int)
    product_id = request.args.get('product_id', type=int)
    movement_type = request.args.get('movement_type')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    query = InventoryMovement.query
    
    if product_id:
        query = query.filter(InventoryMovement.product_id == product_id)
    if movement_type:
        query = query.filter(InventoryMovement.movement_type == movement_type)
    if start_date:
        query = query.filter(InventoryMovement.created_at >= datetime.strptime(start_date, '%Y-%m-%d'))
    if end_date:
        query = query.filter(InventoryMovement.created_at <= datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1))
    
    movements = query.order_by(InventoryMovement.id.desc()).limit(limit).all()
    return jsonify([m.to_dict() for m in movements]), 200

@inventory_bp.route('/api/movements/stats', methods=['GET'])
@jwt_required()
def get_movement_stats():
    """API: إحصائيات حركات المخزون"""
    # إجمالي الوارد
    total_in = db.session.query(func.sum(InventoryMovement.quantity)).filter(
        InventoryMovement.movement_type == 'in'
    ).scalar() or 0
    
    # إجمالي الصادر
    total_out = db.session.query(func.sum(InventoryMovement.quantity)).filter(
        InventoryMovement.movement_type == 'out'
    ).scalar() or 0
    
    # حركات اليوم
    today = datetime.now().date()
    today_movements = InventoryMovement.query.filter(
        func.date(InventoryMovement.created_at) == today
    ).count()
    
    return jsonify({
        'total_in': int(total_in),
        'total_out': int(total_out),
        'net_change': int(total_in - total_out),
        'today_movements': today_movements
    }), 200

@inventory_bp.route('/api/movements/product/<int:product_id>', methods=['GET'])
@jwt_required()
def get_product_movements(product_id):
    """API: حركات منتج محدد"""
    movements = InventoryMovement.query.filter_by(product_id=product_id).order_by(InventoryMovement.id.desc()).limit(50).all()
    return jsonify([m.to_dict() for m in movements]), 200

# =====================================================
# API: منتجات للجرد
# =====================================================

@inventory_bp.route('/api/products', methods=['GET'])
@jwt_required()
def get_products_for_inventory():
    """API: قائمة المنتجات للجرد"""
    products = Product.query.all()
    return jsonify([p.to_dict() for p in products]), 200