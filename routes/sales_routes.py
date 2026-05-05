# routes/sales_routes.py - مسارات المبيعات متكاملة
from flask import Blueprint, render_template, jsonify, request, send_file
from flask_jwt_extended import jwt_required, get_jwt_identity
from databases.models import db, SalesInvoice, SalesInvoiceDetail, SalesReturn, Customer, Product, Warehouse, User
from datetime import datetime, date
from functools import wraps
import io

sales_bp = Blueprint('sales', __name__, url_prefix='/sales')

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

def generate_invoice_number():
    last = SalesInvoice.query.order_by(SalesInvoice.id.desc()).first()
    if last and last.invoice_number:
        num = int(last.invoice_number.split('-')[-1]) + 1
        return f'INV-{num:06d}'
    return 'INV-000001'

# =====================================================
# صفحات HTML
# =====================================================

@sales_bp.route('/')
@sales_bp.route('/invoices')
def sales_invoices_page():
    return render_template('sales/invoices.html', active_page='sales')

@sales_bp.route('/new')
def sales_invoice_new_page():
    return render_template('sales/invoice_form.html', active_page='sales', invoice=None)

@sales_bp.route('/edit/<int:id>')
def sales_invoice_edit_page(id):
    return render_template('sales/invoice_form.html', active_page='sales', invoice_id=id)

@sales_bp.route('/view/<int:id>')
def sales_invoice_view_page(id):
    return render_template('sales/invoice_view.html', active_page='sales', invoice_id=id)

@sales_bp.route('/print/<int:id>')
def sales_invoice_print_page(id):
    return render_template('sales/invoice_print.html', active_page='sales', invoice_id=id)

@sales_bp.route('/pos')
def pos_page():
    return render_template('sales/pos.html', active_page='sales')

@sales_bp.route('/returns')
def sales_returns_page():
    return render_template('sales/returns.html', active_page='sales')

# =====================================================
# API
# =====================================================

@sales_bp.route('/api/invoices', methods=['GET'])
@jwt_required()
def get_invoices():
    limit = request.args.get('limit', 100, type=int)
    invoices = SalesInvoice.query.order_by(SalesInvoice.id.desc()).limit(limit).all()
    return jsonify([inv.to_dict() for inv in invoices]), 200

@sales_bp.route('/api/invoices/<int:inv_id>', methods=['GET'])
@jwt_required()
def get_invoice(inv_id):
    invoice = SalesInvoice.query.get_or_404(inv_id)
    return jsonify(invoice.to_dict()), 200

@sales_bp.route('/api/invoices', methods=['POST'])
@jwt_required()
def create_invoice():
    data = request.get_json()
    user_id = get_jwt_identity()
    
    total = sum(i['quantity'] * i['unit_price'] for i in data['items'])
    tax = total * 0.15
    net = total - data.get('discount', 0) + tax
    
    invoice = SalesInvoice(
        invoice_number=generate_invoice_number(),
        invoice_date=date.today(),
        customer_id=data.get('customer_id'),
        total_amount=total,
        discount=data.get('discount', 0),
        tax_amount=tax,
        net_amount=net,
        paid_amount=data.get('paid_amount', 0),
        remaining_amount=net - data.get('paid_amount', 0),
        status='confirmed' if data.get('paid_amount', 0) >= net else 'partially_paid',
        notes=data.get('notes', ''),
        created_by=user_id
    )
    db.session.add(invoice)
    db.session.flush()
    
    for item in data['items']:
        detail = SalesInvoiceDetail(
            sales_invoice_id=invoice.id,
            product_id=item['product_id'],
            quantity=item['quantity'],
            unit_price=item['unit_price'],
            total_price=item['quantity'] * item['unit_price']
        )
        db.session.add(detail)
        
        # تحديث المخزون
        product = Product.query.get(item['product_id'])
        if product:
            product.current_stock -= item['quantity']
    
    db.session.commit()
    return jsonify({'message': 'تم إنشاء الفاتورة', 'invoice_id': invoice.id}), 201

@sales_bp.route('/api/invoices/<int:inv_id>', methods=['DELETE'])
@jwt_required()
@admin_required()
def delete_invoice(inv_id):
    invoice = SalesInvoice.query.get_or_404(inv_id)
    # استعادة المخزون
    for detail in invoice.details:
        product = Product.query.get(detail.product_id)
        if product:
            product.current_stock += detail.quantity
    db.session.delete(invoice)
    db.session.commit()
    return jsonify({'message': 'تم حذف الفاتورة'}), 200

@sales_bp.route('/api/customers', methods=['GET'])
@jwt_required()
def get_customers_list():
    customers = Customer.query.filter_by(is_active=True).all()
    return jsonify([c.to_dict() for c in customers]), 200

@sales_bp.route('/api/products/search', methods=['GET'])
@jwt_required()
def search_products():
    q = request.args.get('q', '')
    products = Product.query.filter(
        Product.name.contains(q) | Product.product_code.contains(q),
        Product.is_active == True
    ).limit(20).all()
    return jsonify([{
        'id': p.id,
        'name': p.name,
        'product_code': p.product_code,
        'selling_price': float(p.selling_price),
        'current_stock': p.current_stock
    } for p in products]), 200

# أضف هذا المسار في routes/sales_routes.py

