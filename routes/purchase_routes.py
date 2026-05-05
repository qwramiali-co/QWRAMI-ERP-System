# routes/purchase_routes.py - مسارات إدارة المشتريات
from flask import Blueprint, render_template, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from databases.models import db, PurchaseInvoice, PurchaseInvoiceDetail, Supplier, Product, Warehouse, User
from datetime import datetime
from functools import wraps

purchase_bp = Blueprint('purchase', __name__, url_prefix='/purchase')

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

# توليد رقم فاتورة فريد
def generate_invoice_number():
    last_invoice = PurchaseInvoice.query.order_by(PurchaseInvoice.id.desc()).first()
    if last_invoice and last_invoice.invoice_number:
        num = int(last_invoice.invoice_number.split('-')[-1]) + 1
        return f'PO-{num:06d}'
    return 'PO-000001'

# =====================================================
# صفحات HTML (Frontend)
# =====================================================

@purchase_bp.route('/invoices')
def purchase_invoices_page():
    """صفحة قائمة فواتير الشراء"""
    return render_template('purchases/invoices.html', active_page='purchases')

@purchase_bp.route('/invoices/add')
def purchase_invoice_add_page():
    """صفحة إضافة فاتورة شراء جديدة"""
    return render_template('purchases/invoice_form.html', active_page='purchases', invoice=None)

@purchase_bp.route('/invoices/view/<int:id>')
def purchase_invoice_view_page(id):
    """صفحة عرض فاتورة شراء"""
    return render_template('purchases/invoice_view.html', active_page='purchases', invoice_id=id)

@purchase_bp.route('/invoices/edit/<int:id>')
def purchase_invoice_edit_page(id):
    """صفحة تعديل فاتورة شراء"""
    return render_template('purchases/invoice_form.html', active_page='purchases', invoice_id=id)

@purchase_bp.route('/returns')
def purchase_returns_page():
    """صفحة مرتجعات المشتريات"""
    return render_template('purchases/returns.html', active_page='purchases')

# =====================================================
# API (Backend)
# =====================================================

@purchase_bp.route('/api/invoices', methods=['GET'])
@jwt_required()
def get_purchase_invoices():
    """API: الحصول على قائمة فواتير الشراء"""
    limit = request.args.get('limit', 50, type=int)
    invoices = PurchaseInvoice.query.order_by(PurchaseInvoice.id.desc()).limit(limit).all()
    return jsonify([inv.to_dict() for inv in invoices]), 200

@purchase_bp.route('/api/invoices/<int:invoice_id>', methods=['GET'])
@jwt_required()
def get_purchase_invoice(invoice_id):
    """API: الحصول على فاتورة شراء محددة"""
    invoice = PurchaseInvoice.query.get_or_404(invoice_id)
    return jsonify(invoice.to_dict()), 200

@purchase_bp.route('/api/invoices', methods=['POST'])
@jwt_required()
def create_purchase_invoice():
    """API: إنشاء فاتورة شراء جديدة"""
    data = request.get_json()
    user_id = get_jwt_identity()
    
    # حساب الإجماليات
    total_amount = 0
    for item in data.get('items', []):
        total_amount += item.get('quantity', 0) * item.get('unit_price', 0)
    
    discount = data.get('discount', 0)
    tax_amount = data.get('tax_amount', 0)
    net_amount = total_amount - discount + tax_amount
    
    # إنشاء الفاتورة
    invoice = PurchaseInvoice(
        invoice_number=generate_invoice_number(),
        invoice_date=datetime.strptime(data.get('invoice_date'), '%Y-%m-%d').date(),
        supplier_id=data.get('supplier_id'),
        total_amount=total_amount,
        discount=discount,
        tax_amount=tax_amount,
        net_amount=net_amount,
        paid_amount=data.get('paid_amount', 0),
        remaining_amount=net_amount - data.get('paid_amount', 0),
        status=data.get('status', 'draft'),
        payment_due_date=datetime.strptime(data.get('payment_due_date'), '%Y-%m-%d').date() if data.get('payment_due_date') else None,
        notes=data.get('notes', ''),
        created_by=user_id
    )
    
    db.session.add(invoice)
    db.session.flush()
    
    # إضافة تفاصيل الفاتورة وتحديث المخزون
    for item in data.get('items', []):
        detail = PurchaseInvoiceDetail(
            purchase_invoice_id=invoice.id,
            product_id=item.get('product_id'),
            quantity=item.get('quantity'),
            unit_price=item.get('unit_price'),
            total_price=item.get('quantity') * item.get('unit_price'),
            warehouse_id=item.get('warehouse_id', 1)
        )
        db.session.add(detail)
        
        # تحديث المخزون (إذا كانت الفاتورة مؤكدة)
        if invoice.status == 'confirmed':
            product = Product.query.get(item.get('product_id'))
            if product:
                product.current_stock += item.get('quantity')
    
    db.session.commit()
    
    return jsonify({
        'message': 'تم إنشاء فاتورة الشراء بنجاح',
        'invoice': invoice.to_dict()
    }), 201

@purchase_bp.route('/api/invoices/<int:invoice_id>', methods=['PUT'])
@jwt_required()
def update_purchase_invoice(invoice_id):
    """API: تحديث فاتورة شراء"""
    invoice = PurchaseInvoice.query.get_or_404(invoice_id)
    data = request.get_json()
    
    allowed_fields = ['supplier_id', 'discount', 'tax_amount', 'paid_amount', 
                     'status', 'payment_due_date', 'notes']
    
    for field in allowed_fields:
        if field in data and data[field] is not None:
            if field in ['payment_due_date'] and data[field]:
                setattr(invoice, field, datetime.strptime(data[field], '%Y-%m-%d').date())
            else:
                setattr(invoice, field, data[field])
    
    # إعادة حساب المتبقي
    if 'paid_amount' in data:
        invoice.remaining_amount = invoice.net_amount - data['paid_amount']
    
    db.session.commit()
    return jsonify({'message': 'تم تحديث الفاتورة', 'invoice': invoice.to_dict()}), 200

@purchase_bp.route('/api/invoices/<int:invoice_id>', methods=['DELETE'])
@jwt_required()
@admin_required()
def delete_purchase_invoice(invoice_id):
    """API: حذف فاتورة شراء (للمدير فقط)"""
    invoice = PurchaseInvoice.query.get_or_404(invoice_id)
    
    # استعادة المخزون إذا كانت الفاتورة مؤكدة
    if invoice.status == 'confirmed':
        for detail in invoice.details:
            product = Product.query.get(detail.product_id)
            if product:
                product.current_stock -= detail.quantity
    
    db.session.delete(invoice)
    db.session.commit()
    return jsonify({'message': 'تم حذف الفاتورة'}), 200

@purchase_bp.route('/api/invoices/<int:invoice_id>/confirm', methods=['POST'])
@jwt_required()
def confirm_purchase_invoice(invoice_id):
    """API: تأكيد فاتورة شراء (تحديث المخزون)"""
    invoice = PurchaseInvoice.query.get_or_404(invoice_id)
    
    if invoice.status == 'confirmed':
        return jsonify({'error': 'الفاتورة مؤكدة بالفعل'}), 400
    
    # تحديث المخزون
    for detail in invoice.details:
        product = Product.query.get(detail.product_id)
        if product:
            product.current_stock += detail.quantity
    
    invoice.status = 'confirmed'
    db.session.commit()
    
    return jsonify({'message': 'تم تأكيد الفاتورة وتحديث المخزون', 'invoice': invoice.to_dict()}), 200

# =====================================================
# API: الموردين (لربطهم بالفواتير)
# =====================================================

@purchase_bp.route('/api/suppliers', methods=['GET'])
@jwt_required()
def get_suppliers_for_purchase():
    """API: قائمة الموردين (لفواتير الشراء)"""
    from databases.models import Supplier
    suppliers = Supplier.query.filter_by(is_active=True).all()
    return jsonify([s.to_dict() for s in suppliers]), 200

# =====================================================
# API: مرتجعات المشتريات
# =====================================================

@purchase_bp.route('/api/returns', methods=['GET'])
@jwt_required()
def get_purchase_returns():
    """API: قائمة مرتجعات المشتريات"""
    from databases.models import PurchaseReturn
    returns = PurchaseReturn.query.order_by(PurchaseReturn.id.desc()).all()
    return jsonify([r.to_dict() for r in returns]), 200

@purchase_bp.route('/api/returns', methods=['POST'])
@jwt_required()
def create_purchase_return():
    """API: إنشاء مرتجع مشتريات"""
    from databases.models import PurchaseReturn
    data = request.get_json()
    user_id = get_jwt_identity()
    
    # إنشاء المرتجع
    purchase_return = PurchaseReturn(
        return_number=f'PR-{datetime.now().strftime("%Y%m%d%H%M%S")}',
        return_date=datetime.strptime(data.get('return_date'), '%Y-%m-%d').date(),
        purchase_invoice_id=data.get('purchase_invoice_id'),
        supplier_id=data.get('supplier_id'),
        total_amount=data.get('total_amount', 0),
        reason=data.get('reason', ''),
        status='pending',
        created_by=user_id
    )
    
    db.session.add(purchase_return)
    db.session.commit()
    
    # تحديث المخزون (نقص الكمية)
    if data.get('items'):
        for item in data.get('items'):
            product = Product.query.get(item.get('product_id'))
            if product:
                product.current_stock -= item.get('quantity', 0)
    
    db.session.commit()
    
    return jsonify({'message': 'تم إنشاء مرتجع المشتريات', 'return': purchase_return.to_dict()}), 201

@purchase_bp.route('/api/returns/<int:return_id>/approve', methods=['POST'])
@jwt_required()
def approve_purchase_return(return_id):
    """API: اعتماد مرتجع مشتريات"""
    from databases.models import PurchaseReturn
    purchase_return = PurchaseReturn.query.get_or_404(return_id)
    purchase_return.status = 'approved'
    db.session.commit()
    return jsonify({'message': 'تم اعتماد المرتجع'}), 200

# أضف هذا المسار في routes/purchase_routes.py

@purchase_bp.route('/invoices/add')
def purchase_invoice_new_page():
    """صفحة إضافة فاتورة مشتريات جديدة"""
    return render_template('purchases/invoice_form.html', active_page='purchases', invoice=None)