// وظائف عامة للوحة التحكم

// تهيئة القائمة الجانبية
$(document).ready(function() {
    $("#sidebarToggle").on("click", function(e) {
        e.preventDefault();
        $("#wrapper").toggleClass("toggled");
    });
});

// تنسيق الأرقام
function formatNumber(number) {
    return new Intl.NumberFormat('ar-SA').format(number);
}

// تنسيق التاريخ
function formatDate(dateString) {
    if (!dateString) return '-';
    const date = new Date(dateString);
    return date.toLocaleDateString('ar-SA');
}

// تنسيق الوقت
function formatDateTime(dateString) {
    if (!dateString) return '-';
    const date = new Date(dateString);
    return date.toLocaleString('ar-SA');
}

// عرض رسالة نجاح
function showSuccess(message) {
    // يمكن استخدام toast أو swal مؤقت
    swal('✅ ' + message);
}

// عرض رسالة خطأ
function showError(message) {
    swal('❌ ' + message);
}

// عرض رسالة تأكيد
function showConfirm(message, callback) {
    if (confirm(message)) {
        callback();
    }
}

// تحميل القوائم المنسدلة
function loadSelectData(url, selectId, textField = 'name', valueField = 'id') {
    $.get(url, function(data) {
        if (data.success) {
            let options = '<option value="">اختر...</option>';
            data.forEach(item => {
                options += `<option value="${item[valueField]}">${item[textField]}</option>`;
            });
            $(selectId).html(options);
        }
    });
}

// تصدير إلى Excel
function exportToExcel(tableId, filename) {
    const table = document.getElementById(tableId);
    const wb = XLSX.utils.table_to_book(table, {sheet: "Sheet1"});
    XLSX.writeFile(wb, filename + '.xlsx');
}

// طباعة
function printElement(elementId) {
    const printContent = document.getElementById(elementId).innerHTML;
    const originalContent = document.body.innerHTML;
    
    document.body.innerHTML = `
        <div style="padding: 20px; direction: rtl;">
            ${printContent}
        </div>
    `;
    
    window.print();
    document.body.innerHTML = originalContent;
    location.reload();
}