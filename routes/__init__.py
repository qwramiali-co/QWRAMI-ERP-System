from .auth_routes import auth_bp
from .product_routes import product_bp
from .customers_routes import customers_bp
from .suppliers_routes import suppliers_bp
from .dashboard_routes import dashboard_bp
from .sales_routes import sales_bp
from .purchase_routes import purchase_bp
from .inventory_routes import inventory_bp
from .bank_routes import bank_bp
from .accounting_routes import accounting_bp
from .reports_routes import reports_bp  
from .admin_routes import admin_bp  
from .users_routes import users_bp
from .employees_routes import employees_bp

__all__ = ['auth_bp', 'product_bp', 'customers_bp', 'suppliers_bp', 'dashboard_bp', 
           'sales_bp', 'purchase_bp', 'inventory_bp', 'bank_bp', 
           'accounting_bp', 'reports_bp', 'admin_bp', 'users_bp', 'employees_bp']