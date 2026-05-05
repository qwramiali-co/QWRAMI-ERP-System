# app.py - الملف الرئيسي للتطبيق
from flask import Flask,url_for,render_template
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_bcrypt import Bcrypt
from databases.models import db
import os
from datetime import timedelta

# تهيئة التطبيق
app = Flask(__name__)
# استيراد الـ Blueprints

# إعدادات قاعدة البيانات
basedir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{os.path.join(basedir, "safi_erp.db")}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# إعدادات الأمان
app.config['SECRET_KEY'] = 'safi-erp-secret-key-2026'
app.config['JWT_SECRET_KEY'] = 'safi-jwt-secret-key-2026'
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(hours=24)

# تهيئة الملحقات
db.init_app(app)
bcrypt = Bcrypt(app)
jwt = JWTManager(app)
CORS(app)
# في app.py، بعد تعريف db، أضف هذا السطر
with app.app_context():
    db.create_all()
    print("✅ تم إنشاء جميع الجداول في قاعدة البيانات")
    # طباعة أسماء الجداول للتأكد
    from sqlalchemy import inspect
    inspector = inspect(db.engine)
    print("📋 الجداول الموجودة:", inspector.get_table_names())
# استيراد وتسجيل الـ Blueprints
from routes import auth_bp, product_bp, customers_bp, suppliers_bp, users_bp
from routes import dashboard_bp, sales_bp, purchase_bp, inventory_bp,employees_bp
from routes import bank_bp, accounting_bp,reports_bp,admin_bp  

app.register_blueprint(auth_bp)
app.register_blueprint(product_bp)
app.register_blueprint(customers_bp)
app.register_blueprint(suppliers_bp)
app.register_blueprint(dashboard_bp)
app.register_blueprint(sales_bp)
app.register_blueprint(purchase_bp) 
app.register_blueprint(inventory_bp)
app.register_blueprint(bank_bp)
app.register_blueprint(accounting_bp)
app.register_blueprint(reports_bp)
app.register_blueprint(admin_bp)
app.register_blueprint(users_bp)
app.register_blueprint(employees_bp)

# أضف هذه المسارات إلى ملف app.py

@app.route('/profile')
def profile_page():
    """صفحة الملف الشخصي - لا تحتاج توكن لعرض الصفحة، فقط API"""
    return render_template('profile.html', active_page='profile')

@app.route('/help')
def help_page():
    """صفحة المساعدة والدعم"""
    return render_template('help.html', active_page='help')

@app.route('/system-settings')
def system_settings_page():
    """صفحة إعدادات النظام"""
    return render_template('admin/system_settings.html', active_page='admin')
# نقطة البداية
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        print("=" * 60)
        print("🚀 نظام القورمي للمحاسبة - SAFI ERP")
        print("=" * 60)
        print(f"📁 قاعدة البيانات: {app.config['SQLALCHEMY_DATABASE_URI']}")
        print(f"🌐 الخادم: http://localhost:5000")
        print("=" * 60)
        print("\n📝 المسارات المسجلة:")
        print("   /login              - صفحة تسجيل الدخول")
        print("   /dashboard          - لوحة التحكم")
        print("   /products           - إدارة المنتجات")
        print("   /customers          - إدارة العملاء")
        print("   /suppliers          - إدارة الموردين")
        print("=" * 60)
    
    app.run(debug=True, host='0.0.0.0', port=5000)