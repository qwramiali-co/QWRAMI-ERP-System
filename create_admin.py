# create_admin.py - إنشاء قاعدة البيانات والمستخدمين
from app import app
from databases.models import db, User, Role

with app.app_context():
    # حذف الجداول القديمة وإنشاء جديدة
    db.drop_all()
    db.create_all()
    
    print("=" * 60)
    print("📦 جاري إنشاء قاعدة البيانات...")
    print("=" * 60)
    
    # 1. إنشاء الأدوار
    roles = [
        Role(name='مدير النظام', description='صلاحية كاملة على النظام'),
        Role(name='محاسب', description='إدارة الحسابات والقيود المالية'),
        Role(name='أمين مخزن', description='إدارة المخزون والمنتجات'),
        Role(name='كاشير', description='نقطة البيع والصراف'),
    ]
    
    for role in roles:
        db.session.add(role)
    db.session.commit()
    print("  ✅ تم إنشاء الأدوار")
    
    # 2. الحصول على معرفات الأدوار
    admin_role = Role.query.filter_by(name='مدير النظام').first()
    accountant_role = Role.query.filter_by(name='محاسب').first()
    store_role = Role.query.filter_by(name='أمين مخزن').first()
    cashier_role = Role.query.filter_by(name='كاشير').first()
    
    # 3. إنشاء المستخدمين
    users_data = [
        ('admin', 'admin123', 'admin@alqwrami.com', 'مدير النظام', admin_role.id),
        ('accountant', 'accountant123', 'accountant@alqwrami.com', 'أحمد القورمي', accountant_role.id),
        ('storekeeper', 'store123', 'store@alqwrami.com', 'خالد سعيد', store_role.id),
        ('cashier', 'cashier123', 'cashier@alqwrami.com', 'نورة أحمد', cashier_role.id),
    ]
    
    for username, password, email, full_name, role_id in users_data:
        user = User(
            username=username,
            email=email,
            full_name=full_name,
            role_id=role_id,
            is_active=True
        )
        user.set_password(password)
        db.session.add(user)
    
    db.session.commit()
    print("  ✅ تم إنشاء المستخدمين")
    
    print("\n" + "=" * 60)
    print("🎉 تم إنشاء قاعدة البيانات بنجاح!")
    print("=" * 60)
    print("\n📝 بيانات الدخول:")
    print("   ┌───────────────┬──────────────────┐")
    print("   │ المستخدم      │ كلمة المرور      │")
    print("   ├───────────────┼──────────────────┤")
    print("   │ admin         │ admin123         │")
    print("   │ accountant    │ accountant123    │")
    print("   │ storekeeper   │ store123         │")
    print("   │ cashier       │ cashier123       │")
    print("   └───────────────┴──────────────────┘")
    print("\n🚀 الآن قم بتشغيل: python app.py")