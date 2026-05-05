# routes/employees_routes.py - مسارات إدارة الموظفين
from flask import Blueprint, render_template, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from databases.models import db, Employee, User
from datetime import datetime
from functools import wraps

employees_bp = Blueprint('employees', __name__, url_prefix='/employees')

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

# توليد كود موظف
def generate_employee_code():
    last = Employee.query.order_by(Employee.id.desc()).first()
    if last and last.employee_code:
        num = int(last.employee_code.split('-')[-1]) + 1
        return f'EMP-{num:04d}'
    return 'EMP-0001'

# =====================================================
# صفحات HTML (Frontend)
# =====================================================

@employees_bp.route('/')
def employees_page():
    """صفحة قائمة الموظفين"""
    return render_template('people/employees.html', active_page='employees')

@employees_bp.route('/add')
def employee_add_page():
    """صفحة إضافة موظف جديد"""
    return render_template('people/employee_form.html', active_page='employees', employee=None)

@employees_bp.route('/edit/<int:id>')
def employee_edit_page(id):
    """صفحة تعديل موظف"""
    return render_template('people/employee_form.html', active_page='employees', employee_id=id)

# =====================================================
# API (Backend)
# =====================================================

@employees_bp.route('/api/list', methods=['GET'])
@jwt_required()
def get_employees():
    """API: قائمة الموظفين"""
    employees = Employee.query.order_by(Employee.full_name).all()
    return jsonify([e.to_dict() for e in employees]), 200

@employees_bp.route('/api/<int:employee_id>', methods=['GET'])
@jwt_required()
def get_employee(employee_id):
    """API: بيانات موظف محدد"""
    employee = Employee.query.get_or_404(employee_id)
    return jsonify(employee.to_dict()), 200

@employees_bp.route('/api/create', methods=['POST'])
@jwt_required()
def create_employee():
    """API: إنشاء موظف جديد"""
    data = request.get_json()
    
    employee = Employee(
        employee_code=data.get('employee_code') or generate_employee_code(),
        national_id=data.get('national_id'),
        full_name=data.get('full_name'),
        position=data.get('position'),
        department=data.get('department'),
        phone=data.get('phone'),
        mobile=data.get('mobile'),
        email=data.get('email'),
        address=data.get('address'),
        hire_date=datetime.strptime(data.get('hire_date'), '%Y-%m-%d').date() if data.get('hire_date') else None,
        salary=data.get('salary', 0),
        bank_account=data.get('bank_account'),
        emergency_contact=data.get('emergency_contact'),
        emergency_phone=data.get('emergency_phone'),
        notes=data.get('notes'),
        is_active=data.get('is_active', True),
        user_id=data.get('user_id')
    )
    
    db.session.add(employee)
    db.session.commit()
    
    return jsonify({'message': 'تم إضافة الموظف', 'employee': employee.to_dict()}), 201

@employees_bp.route('/api/<int:employee_id>', methods=['PUT'])
@jwt_required()
def update_employee(employee_id):
    """API: تحديث بيانات موظف"""
    employee = Employee.query.get_or_404(employee_id)
    data = request.get_json()
    
    allowed_fields = ['national_id', 'full_name', 'position', 'department', 'phone', 'mobile',
                     'email', 'address', 'salary', 'bank_account', 'emergency_contact', 
                     'emergency_phone', 'notes', 'is_active', 'user_id']
    
    for field in allowed_fields:
        if field in data and data[field] is not None:
            if field == 'hire_date' and data[field]:
                setattr(employee, field, datetime.strptime(data[field], '%Y-%m-%d').date())
            else:
                setattr(employee, field, data[field])
    
    db.session.commit()
    return jsonify({'message': 'تم تحديث الموظف', 'employee': employee.to_dict()}), 200

@employees_bp.route('/api/<int:employee_id>', methods=['DELETE'])
@jwt_required()
@admin_required()
def delete_employee(employee_id):
    """API: حذف موظف"""
    employee = Employee.query.get_or_404(employee_id)
    db.session.delete(employee)
    db.session.commit()
    return jsonify({'message': 'تم حذف الموظف'}), 200

@employees_bp.route('/api/stats', methods=['GET'])
@jwt_required()
def get_employees_stats():
    """API: إحصائيات الموظفين"""
    total = Employee.query.count()
    active = Employee.query.filter_by(is_active=True).count()
    total_salary = db.session.query(db.func.sum(Employee.salary)).scalar() or 0
    avg_salary = total_salary / total if total > 0 else 0
    
    return jsonify({
        'total': total,
        'active': active,
        'inactive': total - active,
        'total_salary': float(total_salary),
        'avg_salary': float(avg_salary)
    }), 200