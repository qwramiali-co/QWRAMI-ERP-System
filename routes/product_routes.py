# routes/product_routes.py - مسارات إدارة المنتجات
from flask import Blueprint, render_template, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from databases.models import db, Product, Category, User
from functools import wraps

product_bp = Blueprint('product', __name__, url_prefix='/products')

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

@product_bp.route('/')
def products_list_page():
    """صفحة قائمة المنتجات"""
    return render_template('products/list.html', active_page='products')

@product_bp.route('/add')
def products_add_page():
    """صفحة إضافة منتج جديد"""
    return render_template('products/form.html', active_page='products', product=None)

@product_bp.route('/edit/<int:id>')
def products_edit_page(id):
    """صفحة تعديل منتج"""
    return render_template('products/form.html', active_page='products', product_id=id)

@product_bp.route('/categories')
def categories_page():
    """صفحة التصنيفات"""
    return render_template('products/categories.html', active_page='products')

@product_bp.route('/low-stock')
def low_stock_page():
    """صفحة المنتجات منخفضة المخزون"""
    return render_template('products/low_stock.html', active_page='products')

# =====================================================
# API (Backend)
# =====================================================

@product_bp.route('/api/list', methods=['GET'])
@jwt_required()
def get_products():
    """API: الحصول على قائمة جميع المنتجات"""
    products = Product.query.all()
    return jsonify([p.to_dict() for p in products]), 200

@product_bp.route('/api/low-stock', methods=['GET'])
@jwt_required()
def get_low_stock_products():
    """API: الحصول على المنتجات منخفضة المخزون"""
    products = Product.query.filter(Product.current_stock <= Product.min_stock).all()
    return jsonify([p.to_dict() for p in products]), 200

@product_bp.route('/api/<int:product_id>', methods=['GET'])
@jwt_required()
def get_product(product_id):
    """API: الحصول على منتج محدد"""
    product = Product.query.get_or_404(product_id)
    return jsonify(product.to_dict()), 200

@product_bp.route('/api/create', methods=['POST'])
@jwt_required()
def create_product():
    """API: إنشاء منتج جديد"""
    data = request.get_json()
    
    # التحقق من وجود الكود
    existing = Product.query.filter_by(product_code=data.get('product_code')).first()
    if existing:
        return jsonify({'error': 'كود المنتج موجود مسبقاً'}), 400
    
    product = Product(
        product_code=data.get('product_code'),
        name=data.get('name'),
        description=data.get('description', ''),
        category_id=data.get('category_id'),
        barcode=data.get('barcode'),
        unit=data.get('unit', 'قطعة'),
        purchase_price=data.get('purchase_price', 0),
        selling_price=data.get('selling_price', 0),
        wholesale_price=data.get('wholesale_price', 0),
        tax_rate=data.get('tax_rate', 0),
        min_stock=data.get('min_stock', 0),
        current_stock=data.get('current_stock', 0)
    )
    
    db.session.add(product)
    db.session.commit()
    
    return jsonify({'message': 'تم إضافة المنتج بنجاح', 'product': product.to_dict()}), 201

@product_bp.route('/api/<int:product_id>', methods=['PUT'])
@jwt_required()
def update_product(product_id):
    """API: تحديث منتج"""
    product = Product.query.get_or_404(product_id)
    data = request.get_json()
    
    allowed_fields = ['name', 'description', 'category_id', 'barcode', 'unit', 
                     'purchase_price', 'selling_price', 'wholesale_price', 
                     'tax_rate', 'min_stock', 'is_active']
    
    for field in allowed_fields:
        if field in data and data[field] is not None:
            setattr(product, field, data[field])
    
    db.session.commit()
    return jsonify({'message': 'تم تحديث المنتج بنجاح', 'product': product.to_dict()}), 200

@product_bp.route('/api/<int:product_id>', methods=['DELETE'])
@jwt_required()
@admin_required()
def delete_product(product_id):
    """API: حذف منتج (للمدير فقط)"""
    product = Product.query.get_or_404(product_id)
    db.session.delete(product)
    db.session.commit()
    return jsonify({'message': 'تم حذف المنتج بنجاح'}), 200

@product_bp.route('/api/stock/<int:product_id>', methods=['PATCH'])
@jwt_required()
def update_stock(product_id):
    """API: تحديث كمية المخزون"""
    product = Product.query.get_or_404(product_id)
    data = request.get_json()
    
    operation = data.get('operation')
    quantity = data.get('quantity', 0)
    
    if operation == 'add':
        product.current_stock += quantity
    elif operation == 'subtract':
        if product.current_stock < quantity:
            return jsonify({'error': 'الكمية المطلوبة أكبر من المخزون المتوفر'}), 400
        product.current_stock -= quantity
    else:
        return jsonify({'error': 'عملية غير صالحة'}), 400
    
    db.session.commit()
    return jsonify({'message': 'تم تحديث المخزون', 'current_stock': product.current_stock}), 200

@product_bp.route('/api/low-stock', methods=['GET'])
@jwt_required()
def get_low_stock_products_api():
    """API: المنتجات منخفضة المخزون"""
    products = Product.query.filter(Product.current_stock <= Product.min_stock).all()
    return jsonify([p.to_dict() for p in products]), 200
# =====================================================
# API: التصنيفات (Categories)
# =====================================================

@product_bp.route('/api/categories', methods=['GET'])
@jwt_required()
def get_categories():
    """API: الحصول على قائمة التصنيفات"""
    categories = Category.query.all()
    return jsonify([c.to_dict() for c in categories]), 200

@product_bp.route('/api/categories', methods=['POST'])
@jwt_required()
@admin_required()
def create_category():
    """API: إنشاء تصنيف جديد"""
    data = request.get_json()
    category = Category(name=data['name'], parent_id=data.get('parent_id'), description=data.get('description'))
    db.session.add(category)
    db.session.commit()
    return jsonify({'message': 'تم إضافة التصنيف', 'category': category.to_dict()}), 201

@product_bp.route('/api/categories/<int:category_id>', methods=['PUT'])
@jwt_required()
@admin_required()
def update_category(category_id):
    """API: تحديث تصنيف"""
    category = Category.query.get_or_404(category_id)
    data = request.get_json()
    if 'name' in data:
        category.name = data['name']
    if 'description' in data:
        category.description = data['description']
    db.session.commit()
    return jsonify({'message': 'تم تحديث التصنيف', 'category': category.to_dict()}), 200

@product_bp.route('/api/categories/<int:category_id>', methods=['DELETE'])
@jwt_required()
@admin_required()
def delete_category(category_id):
    """API: حذف تصنيف"""
    category = Category.query.get_or_404(category_id)
    db.session.delete(category)
    db.session.commit()
    return jsonify({'message': 'تم حذف التصنيف'}), 200

# أضف هذا المسار في routes/product_routes.py

@product_bp.route('/add')
def product_add_page():
    """صفحة إضافة منتج جديد"""
    return render_template('products/form.html', active_page='products', product=None)