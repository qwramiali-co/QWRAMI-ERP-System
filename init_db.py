# =====================================================
# init_db.py - إنشاء قاعدة البيانات والبيانات الأولية
# =====================================================

from app import app
from databases.models import (  # استيراد من databases.models
    db, User, Role, Currency, SystemSetting, FiscalYear,
    ChartOfAccount, Category, Product, Warehouse,
    Customer, Supplier, Employee, BankAccount
)
from datetime import datetime, date

def init_database():
    with app.app_context():
        db.drop_all()
        db.create_all()
        
        print("=" * 60)
        print("✅ تم إنشاء قاعدة البيانات بنجاح!")
        print("=" * 60)
        
        seed_initial_data()

def seed_initial_data():
    print("\n📦 جاري إضافة البيانات الأولية...\n")
    
    # 1. الأدوار
    roles = [
        Role(name='مدير النظام', description='صلاحية كاملة على النظام'),
        Role(name='محاسب', description='إدارة الحسابات والقيود المالية'),
        Role(name='أمين مخزن', description='إدارة المخزون والمنتجات'),
        Role(name='كاشير', description='نقطة البيع والصراف'),
    ]
    for role in roles:
        db.session.add(role)
    db.session.commit()
    print(f"  ✅ تم إضافة {len(roles)} دور")
    
    # 2. المستخدمين
    admin_role = Role.query.filter_by(name='مدير النظام').first()
    users_data = [
        ('admin', 'admin123', 'admin@qwrami.com', 'مدير النظام', admin_role.id),
        ('accountant', 'accountant123', 'accountant@qwrami.com', 'أحمد القورمي', 
         Role.query.filter_by(name='محاسب').first().id),
        ('storekeeper', 'store123', 'store@qwrami.com', 'خالد سعيد',
         Role.query.filter_by(name='أمين مخزن').first().id),
        ('cashier', 'cashier123', 'cashier@qwrami.com', 'نورة أحمد',
         Role.query.filter_by(name='كاشير').first().id),
    ]
    
    for username, password, email, full_name, role_id in users_data:
        user = User(username=username, email=email, full_name=full_name, role_id=role_id, is_active=True)
        user.set_password(password)
        db.session.add(user)
    db.session.commit()
    print(f"  ✅ تم إضافة {len(users_data)} مستخدم")
    
    # 3. العملات
    currencies = [
        Currency(code='YER', name='ريال يمني', name_ar='ريال يمني', symbol='ر.ي', symbol_ar='ر.ي', exchange_rate=1.000000, is_base=True, is_active=True),
        Currency(code='SAR', name='ريال سعودي', name_ar='ريال سعودي', symbol='ر.س', symbol_ar='ر.س', exchange_rate=0.013333, is_base=False, is_active=True),
        Currency(code='USD', name='دولار أمريكي', name_ar='دولار أمريكي', symbol='$', symbol_ar='$', exchange_rate=0.003667, is_base=False, is_active=True),
    ]
    for currency in currencies:
        db.session.add(currency)
    db.session.commit()
    print(f"  ✅ تم إضافة {len(currencies)} عملة")
    
    # 4. إعدادات النظام
    settings = [
        SystemSetting(setting_key='company_name', setting_value='القورمي للمحاسبة', setting_type='text', group='general', description='اسم الشركة'),
        SystemSetting(setting_key='default_currency', setting_value='YER', setting_type='text', group='general', description='العملة الافتراضية'),
        SystemSetting(setting_key='tax_rate', setting_value='15.00', setting_type='number', group='invoice', description='نسبة الضريبة'),
        SystemSetting(setting_key='system_language', setting_value='ar', setting_type='text', group='general', description='لغة النظام'),
    ]
    for setting in settings:
        db.session.add(setting)
    db.session.commit()
    print(f"  ✅ تم إضافة {len(settings)} إعداد نظام")
    
    # 5. التصنيفات
    categories = [
        Category(name='إلكترونيات', description='منتجات إلكترونية'),
        Category(name='ملابس', description='ملابس وأزياء'),
        Category(name='مواد غذائية', description='منتجات غذائية'),
    ]
    for cat in categories:
        db.session.add(cat)
    db.session.commit()
    print(f"  ✅ تم إضافة {len(categories)} تصنيف")
    
    # 6. السنوات المالية
    fiscal_years = [
        FiscalYear(name='2024', start_date=date(2024, 1, 1), end_date=date(2024, 12, 31), is_current=True, status='open'),
        FiscalYear(name='2025', start_date=date(2025, 1, 1), end_date=date(2025, 12, 31), is_current=False, status='pending'),
    ]
    for fy in fiscal_years:
        db.session.add(fy)
    db.session.commit()
    print(f"  ✅ تم إضافة {len(fiscal_years)} سنة مالية")
    
    print("\n" + "=" * 60)
    print("🎉 تم الانتهاء من إضافة جميع البيانات الأولية بنجاح!")
    print("=" * 60)
    print("\n📝 بيانات الدخول إلى النظام:")
    print("   ┌───────────────┬──────────────────┐")
    print("   │ المستخدم      │ كلمة المرور      │")
    print("   ├───────────────┼──────────────────┤")
    print("   │ admin         │ admin123         │")
    print("   │ accountant    │ accountant123    │")
    print("   │ storekeeper   │ store123         │")
    print("   │ cashier       │ cashier123       │")
    print("   └───────────────┴──────────────────┘")
    print("\n🚀 يمكنك الآن تشغيل التطبيق باستخدام: python app.py")

if __name__ == '__main__':
    init_database()