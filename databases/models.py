# =====================================================
# models.py - نماذج قاعدة بيانات نظام صافي المحاسبي
# SAFI ERP System - Database Models
# =====================================================

from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from flask_bcrypt import Bcrypt
import json

# =====================================================
# تهيئة قواعد البيانات
# =====================================================
db = SQLAlchemy()      # للتعامل مع قاعدة البيانات
bcrypt = Bcrypt()      # لتشفير كلمات المرور


# =====================================================
# القسم 1: إدارة المستخدمين والأدوار
# =====================================================

class Role(db.Model):
    """📋 جدول الأدوار - لتحديد صلاحيات كل مستخدم"""
    __tablename__ = 'roles'
    
    id = db.Column(db.Integer, primary_key=True)           # الرقم التسلسلي
    name = db.Column(db.String(50), unique=True, nullable=False)  # اسم الدور (مدير النظام، محاسب، الخ)
    description = db.Column(db.Text)                       # وصف الدور
    created_at = db.Column(db.DateTime, default=datetime.utcnow)  # تاريخ الإنشاء
    
    # العلاقات
    users = db.relationship('User', back_populates='role', lazy=True)
    permissions = db.relationship('RolePermission', back_populates='role', cascade='all, delete-orphan')
    
    def to_dict(self):
        """تحويل البيانات إلى قاموس لسهولة التعامل مع JSON"""
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class User(db.Model):
    """👤 جدول المستخدمين - بيانات الدخول للنظام"""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)           # الرقم التسلسلي
    username = db.Column(db.String(50), unique=True, nullable=False)  # اسم المستخدم
    password_hash = db.Column(db.String(255), nullable=False)         # كلمة المرور المشفرة
    email = db.Column(db.String(100), unique=True)         # البريد الإلكتروني
    full_name = db.Column(db.String(100))                  # الاسم الكامل
    role_id = db.Column(db.Integer, db.ForeignKey('roles.id'))  # معرف الدور
    is_active = db.Column(db.Boolean, default=True)        # هل الحساب نشط؟
    last_login = db.Column(db.DateTime)                    # آخر تاريخ تسجيل دخول
    created_at = db.Column(db.DateTime, default=datetime.utcnow)  # تاريخ الإنشاء
    
    # العلاقات مع الجداول الأخرى
    role = db.relationship('Role', back_populates='users')
    created_purchase_invoices = db.relationship('PurchaseInvoice', foreign_keys='PurchaseInvoice.created_by', backref='creator')
    created_sales_invoices = db.relationship('SalesInvoice', foreign_keys='SalesInvoice.created_by', backref='creator')
    
    def set_password(self, password):
        """تشفير كلمة المرور"""
        self.password_hash = bcrypt.generate_password_hash(password).decode('utf-8')
    
    def check_password(self, password):
        """التحقق من صحة كلمة المرور"""
        return bcrypt.check_password_hash(self.password_hash, password)
    
    def to_dict(self):
        """تحويل بيانات المستخدم إلى قاموس"""
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'full_name': self.full_name,
            'role': self.role.name if self.role else None,
            'role_id': self.role_id,
            'is_active': self.is_active,
            'last_login': self.last_login.isoformat() if self.last_login else None,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class Permission(db.Model):
    """🔐 جدول الصلاحيات - لكل عملية في النظام"""
    __tablename__ = 'permissions'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)  # اسم الصلاحية (مثل: products.create)
    module = db.Column(db.String(50))                              # الوحدة التابعة لها (مثل: المنتجات)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    roles = db.relationship('RolePermission', back_populates='permission', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {'id': self.id, 'name': self.name, 'module': self.module}


class RolePermission(db.Model):
    """🔗 جدول ربط الأدوار بالصلاحيات (علاقة Many-to-Many)"""
    __tablename__ = 'role_permissions'
    
    role_id = db.Column(db.Integer, db.ForeignKey('roles.id'), primary_key=True)
    permission_id = db.Column(db.Integer, db.ForeignKey('permissions.id'), primary_key=True)
    
    role = db.relationship('Role', back_populates='permissions')
    permission = db.relationship('Permission', back_populates='roles')


# =====================================================
# القسم 2: الإعدادات العامة
# =====================================================

class FiscalYear(db.Model):
    """📅 جدول السنوات المالية - لتقسيم العمليات المالية حسب السنة"""
    __tablename__ = 'fiscal_years'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)          # اسم السنة (مثل: 2024)
    start_date = db.Column(db.Date, nullable=False)          # تاريخ بداية السنة
    end_date = db.Column(db.Date, nullable=False)            # تاريخ نهاية السنة
    is_current = db.Column(db.Boolean, default=False)        # هل هي السنة الحالية؟
    status = db.Column(db.Enum('open', 'closed', 'pending', name='fiscal_year_status'), default='pending')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'start_date': self.start_date.isoformat() if self.start_date else None,
            'end_date': self.end_date.isoformat() if self.end_date else None,
            'is_current': self.is_current,
            'status': self.status
        }


class SystemSetting(db.Model):
    """⚙️ جدول إعدادات النظام - لتخزين تكوينات النظام المختلفة"""
    __tablename__ = 'system_settings'
    
    id = db.Column(db.Integer, primary_key=True)
    setting_key = db.Column(db.String(100), unique=True, nullable=False)  # مفتاح الإعداد
    setting_value = db.Column(db.Text)                                     # قيمة الإعداد
    setting_type = db.Column(db.String(50))                               # نوع القيمة (text, number, boolean)
    description = db.Column(db.Text)                                      # وصف الإعداد
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'key': self.setting_key,
            'value': self.setting_value,
            'type': self.setting_type,
            'description': self.description
        }


class Currency(db.Model):
    """💰 جدول العملات - لإدارة العملات المتعددة وأسعار الصرف"""
    __tablename__ = 'currencies'
    
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(3), unique=True, nullable=False)     # كود العملة (SAR, USD, AED)
    name = db.Column(db.String(50), nullable=False)                 # اسم العملة
    symbol = db.Column(db.String(10))                               # الرمز (ر.س, $, د.إ)
    exchange_rate = db.Column(db.Numeric(15, 6), default=1.000000)  # سعر الصرف
    is_base = db.Column(db.Boolean, default=False)                  # هل هي العملة الأساسية؟
    is_active = db.Column(db.Boolean, default=True)                 # هل العملة مفعلة؟
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'code': self.code,
            'name': self.name,
            'symbol': self.symbol,
            'exchange_rate': float(self.exchange_rate) if self.exchange_rate else 1.0,
            'is_base': self.is_base,
            'is_active': self.is_active
        }


# =====================================================
# القسم 3: دليل الحسابات (Chart of Accounts)
# =====================================================

class ChartOfAccount(db.Model):
    """📊 جدول دليل الحسابات - شجرة الحسابات المحاسبية"""
    __tablename__ = 'chart_of_accounts'
    
    id = db.Column(db.Integer, primary_key=True)
    account_code = db.Column(db.String(20), unique=True, nullable=False)  # كود الحساب (مثل: 1-1000)
    account_name = db.Column(db.String(100), nullable=False)              # اسم الحساب
    account_type = db.Column(db.Enum('asset', 'liability', 'equity', 'revenue', 'expense', name='account_type'), nullable=False)
    parent_id = db.Column(db.Integer, db.ForeignKey('chart_of_accounts.id'))  # الحساب الأب (للحسابات الفرعية)
    level = db.Column(db.Integer, default=1)                              # مستوى الحساب في الشجرة
    is_active = db.Column(db.Boolean, default=True)                       # هل الحساب مفعل؟
    balance = db.Column(db.Numeric(15, 2), default=0.00)                  # الرصيد الحالي
    currency_id = db.Column(db.Integer, db.ForeignKey('currencies.id'))   # العملة
    description = db.Column(db.Text)                                      # وصف الحساب
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # العلاقات
    parent = db.relationship('ChartOfAccount', remote_side=[id], backref='children')
    currency = db.relationship('Currency')
    
    def to_dict(self):
        return {
            'id': self.id,
            'account_code': self.account_code,
            'account_name': self.account_name,
            'account_type': self.account_type,
            'parent_id': self.parent_id,
            'level': self.level,
            'is_active': self.is_active,
            'balance': float(self.balance) if self.balance else 0.0,
            'currency': self.currency.code if self.currency else None,
            'description': self.description
        }


# =====================================================
# القسم 4: القيود اليومية والتسوية
# =====================================================

class JournalEntry(db.Model):
    """📝 جدول القيود اليومية - تسجيل جميع العمليات المحاسبية"""
    __tablename__ = 'journal_entries'
    
    id = db.Column(db.Integer, primary_key=True)
    entry_number = db.Column(db.String(50), unique=True, nullable=False)   # رقم القيد
    entry_date = db.Column(db.Date, nullable=False)                        # تاريخ القيد
    fiscal_year_id = db.Column(db.Integer, db.ForeignKey('fiscal_years.id'))  # السنة المالية
    description = db.Column(db.Text)                                       # وصف القيد
    reference = db.Column(db.String(100))                                  # مرجع (رقم الفاتورة مثلاً)
    entry_type = db.Column(db.Enum('normal', 'adjustment', 'closing', name='entry_type'), default='normal')
    is_approved = db.Column(db.Boolean, default=False)                     # هل تم اعتماد القيد؟
    approved_by = db.Column(db.Integer, db.ForeignKey('users.id'))         # من اعتمده
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))          # من أنشأه
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # العلاقات
    fiscal_year = db.relationship('FiscalYear')
    details = db.relationship('JournalDetail', back_populates='journal_entry', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'entry_number': self.entry_number,
            'entry_date': self.entry_date.isoformat() if self.entry_date else None,
            'description': self.description,
            'reference': self.reference,
            'entry_type': self.entry_type,
            'is_approved': self.is_approved,
            'details': [d.to_dict() for d in self.details],
            'total_debit': sum(float(d.debit) for d in self.details),
            'total_credit': sum(float(d.credit) for d in self.details)
        }


class JournalDetail(db.Model):
    """📋 جدول تفاصيل القيد - مدين ودائن لكل حساب"""
    __tablename__ = 'journal_details'
    
    id = db.Column(db.Integer, primary_key=True)
    journal_entry_id = db.Column(db.Integer, db.ForeignKey('journal_entries.id'), nullable=False)
    account_id = db.Column(db.Integer, db.ForeignKey('chart_of_accounts.id'), nullable=False)
    debit = db.Column(db.Numeric(15, 2), default=0.00)      # مبلغ مدين
    credit = db.Column(db.Numeric(15, 2), default=0.00)     # مبلغ دائن
    notes = db.Column(db.Text)                              # ملاحظات إضافية
    
    # العلاقات
    journal_entry = db.relationship('JournalEntry', back_populates='details')
    account = db.relationship('ChartOfAccount')
    
    def to_dict(self):
        return {
            'id': self.id,
            'account_id': self.account_id,
            'account_code': self.account.account_code if self.account else None,
            'account_name': self.account.account_name if self.account else None,
            'debit': float(self.debit) if self.debit else 0.0,
            'credit': float(self.credit) if self.credit else 0.0,
            'notes': self.notes
        }


class ReconciliationEntry(db.Model):
    """🔄 جدول قيود التسوية - لمطابقة الحسابات البنكية"""
    __tablename__ = 'reconciliation_entries'
    
    id = db.Column(db.Integer, primary_key=True)
    journal_entry_id = db.Column(db.Integer, db.ForeignKey('journal_entries.id'))
    account_id = db.Column(db.Integer, db.ForeignKey('chart_of_accounts.id'))
    reconciliation_date = db.Column(db.Date)                    # تاريخ التسوية
    bank_statement_date = db.Column(db.Date)                    # تاريخ كشف البنك
    bank_reference = db.Column(db.String(100))                  # مرجع البنك
    is_reconciled = db.Column(db.Boolean, default=False)        # هل تمت التسوية؟
    reconciled_by = db.Column(db.Integer, db.ForeignKey('users.id'))  # من قام بالتسوية
    reconciled_at = db.Column(db.DateTime)                      # تاريخ التسوية


# =====================================================
# القسم 5: سندات القبض والصرف
# =====================================================

class PaymentVoucher(db.Model):
    """💰 جدول سندات القبض والصرف - إدارة الإيصالات"""
    __tablename__ = 'payment_vouchers'
    
    id = db.Column(db.Integer, primary_key=True)
    voucher_number = db.Column(db.String(50), unique=True, nullable=False)   # رقم السند
    voucher_date = db.Column(db.Date, nullable=False)                        # تاريخ السند
    voucher_type = db.Column(db.Enum('receipt', 'payment', name='voucher_type'), nullable=False)  # قبض/صرف
    amount = db.Column(db.Numeric(15, 2), nullable=False)                    # المبلغ
    account_id = db.Column(db.Integer, db.ForeignKey('chart_of_accounts.id'))  # الحساب المحاسبي
    customer_id = db.Column(db.Integer, db.ForeignKey('customers.id'))       # العميل (إن وجد)
    supplier_id = db.Column(db.Integer, db.ForeignKey('suppliers.id'))       # المورد (إن وجد)
    employee_id = db.Column(db.Integer, db.ForeignKey('employees.id'))       # الموظف (إن وجد)
    payment_method = db.Column(db.Enum('cash', 'bank', 'check', name='payment_method'))  # طريقة الدفع
    bank_account_id = db.Column(db.Integer, db.ForeignKey('bank_accounts.id'))  # حساب البنك
    check_number = db.Column(db.String(50))                                 # رقم الشيك (إن وجد)
    notes = db.Column(db.Text)                                              # ملاحظات
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


# =====================================================
# القسم 6: المنتجات والتصنيفات
# =====================================================

class Category(db.Model):
    """📁 جدول التصنيفات - تنظيم المنتجات في مجموعات"""
    __tablename__ = 'categories'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)        # اسم التصنيف
    parent_id = db.Column(db.Integer, db.ForeignKey('categories.id'))  # التصنيف الأب (للتصنيفات المتعددة المستويات)
    description = db.Column(db.Text)                        # وصف التصنيف
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # العلاقات
    parent = db.relationship('Category', remote_side=[id], backref='children')
    products = db.relationship('Product', back_populates='category')
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'parent_id': self.parent_id,
            'description': self.description,
            'children': [c.to_dict() for c in self.children] if self.children else []
        }


class Product(db.Model):
    """📦 جدول المنتجات - جميع المنتجات والسلع"""
    __tablename__ = 'products'
    
    id = db.Column(db.Integer, primary_key=True)
    product_code = db.Column(db.String(50), unique=True, nullable=False)    # كود المنتج
    barcode = db.Column(db.String(100))                                     # الباركود
    name = db.Column(db.String(200), nullable=False)                        # اسم المنتج
    description = db.Column(db.Text)                                        # وصف المنتج
    category_id = db.Column(db.Integer, db.ForeignKey('categories.id'))     # التصنيف
    unit = db.Column(db.String(20), default='قطعة')                         # وحدة القياس (قطعة، كجم، لتر)
    purchase_price = db.Column(db.Numeric(15, 2), default=0.00)            # سعر الشراء
    selling_price = db.Column(db.Numeric(15, 2), default=0.00)             # سعر البيع
    wholesale_price = db.Column(db.Numeric(15, 2))                          # سعر الجملة
    tax_rate = db.Column(db.Numeric(5, 2), default=0.00)                   # نسبة الضريبة
    min_stock = db.Column(db.Integer, default=0)                           # الحد الأدنى للمخزون (للتنبيه)
    max_stock = db.Column(db.Integer)                                       # الحد الأقصى للمخزون
    current_stock = db.Column(db.Integer, default=0)                       # المخزون الحالي
    is_active = db.Column(db.Boolean, default=True)                        # هل المنتج مفعل؟
    image_url = db.Column(db.String(500))                                   # رابط صورة المنتج
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # العلاقات
    category = db.relationship('Category', back_populates='products')
    movements = db.relationship('InventoryMovement', back_populates='product')
    purchase_details = db.relationship('PurchaseInvoiceDetail', back_populates='product')
    sales_details = db.relationship('SalesInvoiceDetail', back_populates='product')
    
    def to_dict(self):
        """تحويل بيانات المنتج إلى قاموس مع حساب حالة المخزون"""
        stock_status = 'جيد'
        if self.current_stock <= self.min_stock:
            stock_status = 'منخفض'
        elif self.current_stock == 0:
            stock_status = 'نفد'
        
        return {
            'id': self.id,
            'product_code': self.product_code,
            'barcode': self.barcode,
            'name': self.name,
            'description': self.description,
            'category': self.category.name if self.category else None,
            'category_id': self.category_id,
            'unit': self.unit,
            'purchase_price': float(self.purchase_price) if self.purchase_price else 0.0,
            'selling_price': float(self.selling_price) if self.selling_price else 0.0,
            'wholesale_price': float(self.wholesale_price) if self.wholesale_price else 0.0,
            'tax_rate': float(self.tax_rate) if self.tax_rate else 0.0,
            'min_stock': self.min_stock,
            'max_stock': self.max_stock,
            'current_stock': self.current_stock or 0,
            'is_active': self.is_active,
            'stock_status': stock_status,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class Warehouse(db.Model):
    """🏢 جدول المخازن - إدارة فروع المستودعات"""
    __tablename__ = 'warehouses'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)        # اسم المخزن
    location = db.Column(db.String(200))                    # الموقع
    manager_id = db.Column(db.Integer, db.ForeignKey('users.id'))  # مدير المخزن
    is_active = db.Column(db.Boolean, default=True)         # هل المخزن مفعل؟
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    manager = db.relationship('User')
    movements = db.relationship('InventoryMovement', back_populates='warehouse')
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'location': self.location,
            'manager': self.manager.full_name if self.manager else None,
            'is_active': self.is_active
        }


class InventoryMovement(db.Model):
    """📊 جدول حركات المخزون - تسجيل جميع عمليات الدخول والخروج"""
    __tablename__ = 'inventory_movements'
    
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)  # المنتج
    warehouse_id = db.Column(db.Integer, db.ForeignKey('warehouses.id'))              # المخزن
    movement_type = db.Column(db.Enum('in', 'out', 'transfer', 'adjustment', name='movement_type'), nullable=False)  # نوع الحركة
    quantity = db.Column(db.Integer, nullable=False)                                   # الكمية
    unit_price = db.Column(db.Numeric(15, 2))                                          # سعر الوحدة
    total_amount = db.Column(db.Numeric(15, 2))                                        # الإجمالي
    reference_type = db.Column(db.String(50))                                          # نوع المرجع (فاتورة شراء، فاتورة بيع)
    reference_id = db.Column(db.Integer)                                               # رقم المرجع
    movement_date = db.Column(db.DateTime, default=datetime.utcnow)                   # تاريخ الحركة
    notes = db.Column(db.Text)                                                         # ملاحظات
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    # العلاقات
    product = db.relationship('Product', back_populates='movements')
    warehouse = db.relationship('Warehouse', back_populates='movements')


class InventoryCount(db.Model):
    """📋 جدول جرد المخزون - عملية الجرد الدوري"""
    __tablename__ = 'inventory_counts'
    
    id = db.Column(db.Integer, primary_key=True)
    count_number = db.Column(db.String(50), unique=True, nullable=False)  # رقم الجرد
    warehouse_id = db.Column(db.Integer, db.ForeignKey('warehouses.id'))  # المخزن
    count_date = db.Column(db.Date, nullable=False)                       # تاريخ الجرد
    status = db.Column(db.Enum('pending', 'in_progress', 'completed', 'cancelled', name='count_status'), default='pending')
    notes = db.Column(db.Text)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    warehouse = db.relationship('Warehouse')
    details = db.relationship('InventoryCountDetail', back_populates='inventory_count', cascade='all, delete-orphan')


class InventoryCountDetail(db.Model):
    """📝 جدول تفاصيل الجرد - المنتجات التي تم جردها"""
    __tablename__ = 'inventory_count_details'
    
    id = db.Column(db.Integer, primary_key=True)
    inventory_count_id = db.Column(db.Integer, db.ForeignKey('inventory_counts.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    expected_quantity = db.Column(db.Integer)      # الكمية المتوقعة (من النظام)
    actual_quantity = db.Column(db.Integer)        # الكمية الفعلية (الموجودة)
    difference = db.Column(db.Integer)              # الفرق
    notes = db.Column(db.Text)
    
    inventory_count = db.relationship('InventoryCount', back_populates='details')
    product = db.relationship('Product')


# =====================================================
# القسم 7: إدارة الأشخاص
# =====================================================

class Customer(db.Model):
    """👥 جدول العملاء - جميع عملاء الشركة"""
    __tablename__ = 'customers'
    
    id = db.Column(db.Integer, primary_key=True)
    customer_code = db.Column(db.String(50), unique=True, nullable=False)  # كود العميل
    name = db.Column(db.String(200), nullable=False)                       # اسم العميل
    contact_person = db.Column(db.String(100))                              # شخص التواصل
    phone = db.Column(db.String(20))                                        # رقم الهاتف
    mobile = db.Column(db.String(20))                                       # رقم الجوال
    email = db.Column(db.String(100))                                       # البريد الإلكتروني
    address = db.Column(db.Text)                                            # العنوان
    tax_number = db.Column(db.String(50))                                   # الرقم الضريبي
    credit_limit = db.Column(db.Numeric(15, 2))                             # الحد الائتماني
    current_balance = db.Column(db.Numeric(15, 2), default=0.00)           # الرصيد الحالي (مدين/دائن)
    is_active = db.Column(db.Boolean, default=True)                        # هل العميل نشط؟
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'customer_code': self.customer_code,
            'name': self.name,
            'contact_person': self.contact_person,
            'phone': self.phone,
            'mobile': self.mobile,
            'email': self.email,
            'address': self.address,
            'tax_number': self.tax_number,
            'credit_limit': float(self.credit_limit) if self.credit_limit else 0,
            'current_balance': float(self.current_balance) if self.current_balance else 0,
            'is_active': self.is_active
        }


class Supplier(db.Model):
    """🏭 جدول الموردين - جميع موردي الشركة"""
    __tablename__ = 'suppliers'
    
    id = db.Column(db.Integer, primary_key=True)
    supplier_code = db.Column(db.String(50), unique=True, nullable=False)  # كود المورد
    name = db.Column(db.String(200), nullable=False)                       # اسم المورد
    contact_person = db.Column(db.String(100))                              # شخص التواصل
    phone = db.Column(db.String(20))                                        # رقم الهاتف
    mobile = db.Column(db.String(20))                                       # رقم الجوال
    email = db.Column(db.String(100))                                       # البريد الإلكتروني
    address = db.Column(db.Text)                                            # العنوان
    tax_number = db.Column(db.String(50))                                   # الرقم الضريبي
    payment_terms = db.Column(db.Integer)                                   # شروط الدفع (عدد الأيام)
    current_balance = db.Column(db.Numeric(15, 2), default=0.00)           # الرصيد الحالي
    is_active = db.Column(db.Boolean, default=True)                        # هل المورد نشط؟
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'supplier_code': self.supplier_code,
            'name': self.name,
            'contact_person': self.contact_person,
            'phone': self.phone,
            'mobile': self.mobile,
            'email': self.email,
            'address': self.address,
            'tax_number': self.tax_number,
            'payment_terms': self.payment_terms,
            'current_balance': float(self.current_balance) if self.current_balance else 0,
            'is_active': self.is_active
        }


class Employee(db.Model):
    """👔 جدول الموظفين - جميع موظفي الشركة"""
    __tablename__ = 'employees'
    
    id = db.Column(db.Integer, primary_key=True)
    employee_code = db.Column(db.String(50), unique=True, nullable=False)  # كود الموظف
    national_id = db.Column(db.String(20))                                  # رقم الهوية الوطنية
    full_name = db.Column(db.String(100), nullable=False)                  # الاسم الكامل
    position = db.Column(db.String(100))                                    # المنصب
    department = db.Column(db.String(100))                                  # القسم
    phone = db.Column(db.String(20))                                        # رقم الهاتف
    email = db.Column(db.String(100))                                       # البريد الإلكتروني
    hire_date = db.Column(db.Date)                                          # تاريخ التعيين
    salary = db.Column(db.Numeric(10, 2))                                   # الراتب
    is_active = db.Column(db.Boolean, default=True)                        # هل الموظف نشط؟
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))             # ربط بحساب المستخدم (إن وجد)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'employee_code': self.employee_code,
            'national_id': self.national_id,
            'full_name': self.full_name,
            'position': self.position,
            'department': self.department,
            'phone': self.phone,
            'email': self.email,
            'hire_date': self.hire_date.isoformat() if self.hire_date else None,
            'salary': float(self.salary) if self.salary else 0,
            'is_active': self.is_active
        }


# =====================================================
# القسم 8: المشتريات (Purchase)
# =====================================================

class PurchaseInvoice(db.Model):
    """📥 جدول فواتير الشراء - فواتير المشتريات من الموردين"""
    __tablename__ = 'purchase_invoices'
    
    id = db.Column(db.Integer, primary_key=True)
    invoice_number = db.Column(db.String(50), unique=True, nullable=False)   # رقم الفاتورة
    invoice_date = db.Column(db.Date, nullable=False)                        # تاريخ الفاتورة
    supplier_id = db.Column(db.Integer, db.ForeignKey('suppliers.id'))       # المورد
    total_amount = db.Column(db.Numeric(15, 2), nullable=False)              # الإجمالي قبل الخصم
    discount = db.Column(db.Numeric(15, 2), default=0.00)                    # قيمة الخصم
    tax_amount = db.Column(db.Numeric(15, 2), default=0.00)                  # قيمة الضريبة
    net_amount = db.Column(db.Numeric(15, 2), nullable=False)                # الإجمالي بعد الخصم والضريبة
    paid_amount = db.Column(db.Numeric(15, 2), default=0.00)                 # المبلغ المدفوع
    remaining_amount = db.Column(db.Numeric(15, 2))                          # المبلغ المتبقي
    status = db.Column(db.Enum('draft', 'confirmed', 'partially_paid', 'paid', 'cancelled', name='invoice_status'), default='draft')
    payment_due_date = db.Column(db.Date)                                    # تاريخ استحقاق الدفع
    notes = db.Column(db.Text)                                               # ملاحظات
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    approved_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # العلاقات
    supplier = db.relationship('Supplier')
    details = db.relationship('PurchaseInvoiceDetail', back_populates='invoice', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'invoice_number': self.invoice_number,
            'invoice_date': self.invoice_date.isoformat() if self.invoice_date else None,
            'supplier_id': self.supplier_id,
            'supplier_name': self.supplier.name if self.supplier else None,
            'total_amount': float(self.total_amount) if self.total_amount else 0,
            'discount': float(self.discount) if self.discount else 0,
            'tax_amount': float(self.tax_amount) if self.tax_amount else 0,
            'net_amount': float(self.net_amount) if self.net_amount else 0,
            'paid_amount': float(self.paid_amount) if self.paid_amount else 0,
            'remaining_amount': float(self.remaining_amount) if self.remaining_amount else 0,
            'status': self.status,
            'payment_due_date': self.payment_due_date.isoformat() if self.payment_due_date else None,
            'details': [d.to_dict() for d in self.details]
        }


class PurchaseInvoiceDetail(db.Model):
    """📋 جدول تفاصيل فواتير الشراء - المنتجات في كل فاتورة"""
    __tablename__ = 'purchase_invoice_details'
    
    id = db.Column(db.Integer, primary_key=True)
    purchase_invoice_id = db.Column(db.Integer, db.ForeignKey('purchase_invoices.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)          # الكمية
    unit_price = db.Column(db.Numeric(15, 2), nullable=False) # سعر الوحدة
    total_price = db.Column(db.Numeric(15, 2), nullable=False) # الإجمالي
    warehouse_id = db.Column(db.Integer, db.ForeignKey('warehouses.id'))
    
    invoice = db.relationship('PurchaseInvoice', back_populates='details')
    product = db.relationship('Product', back_populates='purchase_details')
    warehouse = db.relationship('Warehouse')


class PurchaseReturn(db.Model):
    """🔄 جدول مرتجعات المشتريات - إرجاع منتجات للموردين"""
    __tablename__ = 'purchase_returns'
    
    id = db.Column(db.Integer, primary_key=True)
    return_number = db.Column(db.String(50), unique=True, nullable=False)   # رقم الإرجاع
    return_date = db.Column(db.Date, nullable=False)                        # تاريخ الإرجاع
    purchase_invoice_id = db.Column(db.Integer, db.ForeignKey('purchase_invoices.id'))
    supplier_id = db.Column(db.Integer, db.ForeignKey('suppliers.id'))
    total_amount = db.Column(db.Numeric(15, 2))                              # قيمة المرتجع
    reason = db.Column(db.Text)                                              # سبب الإرجاع
    status = db.Column(db.Enum('pending', 'approved', 'completed', 'cancelled', name='return_status'), default='pending')
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


# =====================================================
# القسم 9: المبيعات (Sales)
# =====================================================

class SalesInvoice(db.Model):
    """📤 جدول فواتير البيع - فواتير المبيعات للعملاء"""
    __tablename__ = 'sales_invoices'
    
    id = db.Column(db.Integer, primary_key=True)
    invoice_number = db.Column(db.String(50), unique=True, nullable=False)   # رقم الفاتورة
    invoice_date = db.Column(db.Date, nullable=False)                        # تاريخ الفاتورة
    customer_id = db.Column(db.Integer, db.ForeignKey('customers.id'))       # العميل
    total_amount = db.Column(db.Numeric(15, 2), nullable=False)              # الإجمالي
    discount = db.Column(db.Numeric(15, 2), default=0.00)                    # الخصم
    tax_amount = db.Column(db.Numeric(15, 2), default=0.00)                  # الضريبة
    net_amount = db.Column(db.Numeric(15, 2), nullable=False)                # الصافي
    paid_amount = db.Column(db.Numeric(15, 2), default=0.00)                 # المدفوع
    remaining_amount = db.Column(db.Numeric(15, 2))                          # المتبقي
    status = db.Column(db.Enum('draft', 'confirmed', 'partially_paid', 'paid', 'cancelled', name='sales_invoice_status'), default='draft')
    payment_due_date = db.Column(db.Date)                                    # تاريخ الاستحقاق
    notes = db.Column(db.Text)                                               # ملاحظات
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    approved_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # العلاقات
    customer = db.relationship('Customer')
    details = db.relationship('SalesInvoiceDetail', back_populates='invoice', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'invoice_number': self.invoice_number,
            'invoice_date': self.invoice_date.isoformat() if self.invoice_date else None,
            'customer_id': self.customer_id,
            'customer_name': self.customer.name if self.customer else None,
            'total_amount': float(self.total_amount) if self.total_amount else 0,
            'discount': float(self.discount) if self.discount else 0,
            'tax_amount': float(self.tax_amount) if self.tax_amount else 0,
            'net_amount': float(self.net_amount) if self.net_amount else 0,
            'paid_amount': float(self.paid_amount) if self.paid_amount else 0,
            'remaining_amount': float(self.remaining_amount) if self.remaining_amount else 0,
            'status': self.status,
            'payment_due_date': self.payment_due_date.isoformat() if self.payment_due_date else None,
            'details': [d.to_dict() for d in self.details]
        }


class SalesInvoiceDetail(db.Model):
    """📋 جدول تفاصيل فواتير البيع - المنتجات المباعة في كل فاتورة"""
    __tablename__ = 'sales_invoice_details'
    
    id = db.Column(db.Integer, primary_key=True)
    sales_invoice_id = db.Column(db.Integer, db.ForeignKey('sales_invoices.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)          # الكمية
    unit_price = db.Column(db.Numeric(15, 2), nullable=False) # سعر الوحدة
    total_price = db.Column(db.Numeric(15, 2), nullable=False) # الإجمالي
    warehouse_id = db.Column(db.Integer, db.ForeignKey('warehouses.id'))
    
    invoice = db.relationship('SalesInvoice', back_populates='details')
    product = db.relationship('Product', back_populates='sales_details')
    warehouse = db.relationship('Warehouse')
    
    def to_dict(self):
        return {
            'id': self.id,
            'product_id': self.product_id,
            'product_name': self.product.name if self.product else None,
            'quantity': self.quantity,
            'unit_price': float(self.unit_price) if self.unit_price else 0,
            'total_price': float(self.total_price) if self.total_price else 0,
            'warehouse_id': self.warehouse_id
        }


class SalesReturn(db.Model):
    """🔄 جدول مرتجعات المبيعات - إرجاع منتجات من العملاء"""
    __tablename__ = 'sales_returns'
    
    id = db.Column(db.Integer, primary_key=True)
    return_number = db.Column(db.String(50), unique=True, nullable=False)
    return_date = db.Column(db.Date, nullable=False)
    sales_invoice_id = db.Column(db.Integer, db.ForeignKey('sales_invoices.id'))
    customer_id = db.Column(db.Integer, db.ForeignKey('customers.id'))
    total_amount = db.Column(db.Numeric(15, 2))
    reason = db.Column(db.Text)
    status = db.Column(db.Enum('pending', 'approved', 'completed', 'cancelled', name='sales_return_status'), default='pending')
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


# =====================================================
# القسم 10: الصندوق والبنوك
# =====================================================

class CashRegister(db.Model):
    """💰 جدول صناديق الخزينة - إدارة الصندوق اليومي"""
    __tablename__ = 'cash_registers'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)             # اسم الصندوق
    cashier_id = db.Column(db.Integer, db.ForeignKey('users.id')) # الكاشير المسؤول
    opening_balance = db.Column(db.Numeric(15, 2), default=0.00)  # الرصيد الافتتاحي
    current_balance = db.Column(db.Numeric(15, 2), default=0.00)  # الرصيد الحالي
    status = db.Column(db.Enum('open', 'closed', name='cash_status'), default='closed')
    opened_at = db.Column(db.DateTime)                            # وقت الفتح
    closed_at = db.Column(db.DateTime)                            # وقت الإغلاق
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    cashier = db.relationship('User')
    movements = db.relationship('CashMovement', back_populates='cash_register', cascade='all, delete-orphan')


class CashMovement(db.Model):
    """💵 جدول حركات الصندوق - كل إيداع وسحب"""
    __tablename__ = 'cash_movements'
    
    id = db.Column(db.Integer, primary_key=True)
    cash_register_id = db.Column(db.Integer, db.ForeignKey('cash_registers.id'), nullable=False)
    movement_type = db.Column(db.Enum('in', 'out', name='cash_movement_type'), nullable=False)  # إيداع/سحب
    amount = db.Column(db.Numeric(15, 2), nullable=False)          # المبلغ
    reference_type = db.Column(db.String(50))                       # نوع المرجع (فاتورة بيع، سند صرف)
    reference_id = db.Column(db.Integer)                            # رقم المرجع
    notes = db.Column(db.Text)                                      # ملاحظات
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    cash_register = db.relationship('CashRegister', back_populates='movements')


class BankAccount(db.Model):
    """🏦 جدول الحسابات البنكية - حسابات الشركة في البنوك"""
    __tablename__ = 'bank_accounts'
    
    id = db.Column(db.Integer, primary_key=True)
    account_number = db.Column(db.String(50), unique=True, nullable=False)  # رقم الحساب
    account_name = db.Column(db.String(100), nullable=False)                # اسم الحساب
    bank_name = db.Column(db.String(100))                                   # اسم البنك
    iban = db.Column(db.String(50))                                         # رقم الآيبان
    swift_code = db.Column(db.String(20))                                   # رمز SWIFT
    currency_id = db.Column(db.Integer, db.ForeignKey('currencies.id'))    # العملة
    current_balance = db.Column(db.Numeric(15, 2), default=0.00)           # الرصيد الحالي
    is_active = db.Column(db.Boolean, default=True)                        # هل الحساب مفعل؟
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    currency = db.relationship('Currency')
    transactions = db.relationship('BankTransaction', back_populates='bank_account', cascade='all, delete-orphan')


class BankTransaction(db.Model):
    """💳 جدول الحركات البنكية - إيداعات وسحوبات البنك"""
    __tablename__ = 'bank_transactions'
    
    id = db.Column(db.Integer, primary_key=True)
    bank_account_id = db.Column(db.Integer, db.ForeignKey('bank_accounts.id'), nullable=False)
    transaction_type = db.Column(db.Enum('deposit', 'withdrawal', 'transfer', name='bank_transaction_type'), nullable=False)
    amount = db.Column(db.Numeric(15, 2), nullable=False)
    reference_number = db.Column(db.String(100))      # رقم المرجع / الإشعار
    transaction_date = db.Column(db.Date)             # تاريخ العملية
    notes = db.Column(db.Text)
    is_reconciled = db.Column(db.Boolean, default=False)  # هل تمت تسويتها؟
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    bank_account = db.relationship('BankAccount', back_populates='transactions')


# =====================================================
# القسم 11: نقطة البيع (POS)
# =====================================================

class PosSession(db.Model):
    """🖥️ جدول جلسات POS - جلسات عمل نقاط البيع"""
    __tablename__ = 'pos_sessions'
    
    id = db.Column(db.Integer, primary_key=True)
    session_number = db.Column(db.String(50), unique=True, nullable=False)  # رقم الجلسة
    cashier_id = db.Column(db.Integer, db.ForeignKey('users.id'))            # الكاشير
    cash_register_id = db.Column(db.Integer, db.ForeignKey('cash_registers.id'))  # الصندوق المستخدم
    opening_balance = db.Column(db.Numeric(15, 2))                           # الرصيد الافتتاحي
    opening_time = db.Column(db.DateTime)                                    # وقت بدء الجلسة
    closing_balance = db.Column(db.Numeric(15, 2))                           # الرصيد الختامي
    closing_time = db.Column(db.DateTime)                                    # وقت إنهاء الجلسة
    total_sales = db.Column(db.Numeric(15, 2))                               # إجمالي المبيعات
    status = db.Column(db.Enum('open', 'closed', name='pos_session_status'), default='open')
    notes = db.Column(db.Text)
    
    cashier = db.relationship('User')
    cash_register = db.relationship('CashRegister')
    transactions = db.relationship('PosTransaction', back_populates='session', cascade='all, delete-orphan')


class PosTransaction(db.Model):
    """🧾 جدول معاملات POS - كل عملية بيع في نقطة البيع"""
    __tablename__ = 'pos_transactions'
    
    id = db.Column(db.Integer, primary_key=True)
    pos_session_id = db.Column(db.Integer, db.ForeignKey('pos_sessions.id'))
    sales_invoice_id = db.Column(db.Integer, db.ForeignKey('sales_invoices.id'))
    customer_id = db.Column(db.Integer, db.ForeignKey('customers.id'))
    total_amount = db.Column(db.Numeric(15, 2))
    payment_type = db.Column(db.Enum('cash', 'card', 'bank_transfer', 'credit', name='pos_payment_type'))  # طرق الدفع
    paid_amount = db.Column(db.Numeric(15, 2))
    change_amount = db.Column(db.Numeric(15, 2))
    transaction_time = db.Column(db.DateTime, default=datetime.utcnow)
    
    session = db.relationship('PosSession', back_populates='transactions')
    sales_invoice = db.relationship('SalesInvoice')
    customer = db.relationship('Customer')


# =====================================================
# القسم 12: التقارير المالية المخزنة
# =====================================================

class InventoryReport(db.Model):
    """📊 جدول تقارير المخزون - تقارير دورية عن المخزون"""
    __tablename__ = 'inventory_reports'
    
    id = db.Column(db.Integer, primary_key=True)
    report_date = db.Column(db.Date)                          # تاريخ التقرير
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'))
    beginning_balance = db.Column(db.Integer)                 # رصيد أول المدة
    purchases = db.Column(db.Integer)                         # المشتريات
    sales = db.Column(db.Integer)                             # المبيعات
    returns_in = db.Column(db.Integer)                        # مرتجعات المشتريات
    returns_out = db.Column(db.Integer)                       # مرتجعات المبيعات
    ending_balance = db.Column(db.Integer)                    # رصيد آخر المدة
    total_value = db.Column(db.Numeric(15, 2))                # القيمة الإجمالية
    generated_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    product = db.relationship('Product')