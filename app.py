from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory, abort
from werkzeug.utils import secure_filename
from functools import wraps
from datetime import datetime
import os
import sqlite3

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')
DB_PATH = os.path.join(BASE_DIR, 'database.db')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'pdf'}

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'change-this-secret-key')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

APP_USERNAME = os.environ.get('APP_USERNAME', 'admin')
APP_PASSWORD = os.environ.get('APP_PASSWORD', '123456')
BUSINESS_NAME = os.environ.get('BUSINESS_NAME', 'Bermudez Notary Multiservice')
BUSINESS_PHONE = os.environ.get('BUSINESS_PHONE', '502-600-6225')
BUSINESS_EMAIL = os.environ.get('BUSINESS_EMAIL', '')
BUSINESS_CITY = os.environ.get('BUSINESS_CITY', 'Louisville, Kentucky')

os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_column(conn, table_name, column_name, column_def):
    cols = [row['name'] for row in conn.execute(f"PRAGMA table_info({table_name})").fetchall()]
    if column_name not in cols:
        conn.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_def}")


def init_db():
    conn = get_db_connection()
    conn.execute('''
        CREATE TABLE IF NOT EXISTS clients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            phone TEXT,
            email TEXT,
            passport_number TEXT,
            date_of_birth TEXT,
            process_type TEXT,
            notes TEXT,
            status TEXT DEFAULT 'Pendiente',
            id_file TEXT,
            passport_file TEXT,
            photo_file TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    ''')

    extra_columns = {
        'service_fee': "REAL DEFAULT 0",
        'government_fee': "REAL DEFAULT 0",
        'shipping_fee': "REAL DEFAULT 0",
        'amount_paid': "REAL DEFAULT 0",
        'payment_method': "TEXT",
        'payment_status': "TEXT DEFAULT 'Pendiente'",
        'tracking_number': "TEXT",
        'reference_code': "TEXT",
        'check_application': "INTEGER DEFAULT 0",
        'check_id_copy': "INTEGER DEFAULT 0",
        'check_passport_copy': "INTEGER DEFAULT 0",
        'check_passport_original': "INTEGER DEFAULT 0",
        'check_photo': "INTEGER DEFAULT 0",
        'check_money_order': "INTEGER DEFAULT 0",
        'check_return_envelope': "INTEGER DEFAULT 0",
        'check_signed_form': "INTEGER DEFAULT 0",
    }
    for name, definition in extra_columns.items():
        ensure_column(conn, 'clients', name, definition)

    conn.commit()
    conn.close()


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


def save_upload(file_storage, prefix):
    if not file_storage or file_storage.filename == '':
        return None
    if allowed_file(file_storage.filename):
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        filename = secure_filename(file_storage.filename)
        final_name = f"{prefix}_{timestamp}_{filename}"
        file_storage.save(os.path.join(app.config['UPLOAD_FOLDER'], final_name))
        return final_name
    return None


def checkbox_value(form, name):
    return 1 if form.get(name) == 'on' else 0


def to_float(value):
    try:
        return round(float(value or 0), 2)
    except (TypeError, ValueError):
        return 0.0


def total_due(client_or_form):
    return round(
        to_float(client_or_form.get('service_fee'))
        + to_float(client_or_form.get('government_fee'))
        + to_float(client_or_form.get('shipping_fee')),
        2,
    )


def checklist_progress(client):
    keys = [
        'check_application', 'check_id_copy', 'check_passport_copy', 'check_passport_original',
        'check_photo', 'check_money_order', 'check_return_envelope', 'check_signed_form'
    ]
    done = sum(1 for key in keys if int(client[key] or 0) == 1)
    return done, len(keys)


def build_reference_code():
    return f"CUBA-{datetime.now().strftime('%Y%m%d-%H%M%S')}"


@app.context_processor
def inject_globals():
    return {
        'BUSINESS_NAME': BUSINESS_NAME,
        'BUSINESS_PHONE': BUSINESS_PHONE,
        'BUSINESS_EMAIL': BUSINESS_EMAIL,
        'BUSINESS_CITY': BUSINESS_CITY,
    }


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        if username == APP_USERNAME and password == APP_PASSWORD:
            session['user'] = username
            return redirect(url_for('dashboard'))
        flash('Usuario o contraseña incorrectos.')
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


@app.route('/')
@login_required
def dashboard():
    q = (request.args.get('q') or '').strip()
    conn = get_db_connection()

    if q:
        like = f"%{q}%"
        clients = conn.execute('''
            SELECT * FROM clients
            WHERE full_name LIKE ? OR passport_number LIKE ? OR phone LIKE ? OR reference_code LIKE ?
            ORDER BY created_at DESC
        ''', (like, like, like, like)).fetchall()
    else:
        clients = conn.execute('SELECT * FROM clients ORDER BY created_at DESC').fetchall()

    stats = {
        'total': conn.execute('SELECT COUNT(*) AS c FROM clients').fetchone()['c'],
        'pending': conn.execute("SELECT COUNT(*) AS c FROM clients WHERE status = 'Pendiente'").fetchone()['c'],
        'ready': conn.execute("SELECT COUNT(*) AS c FROM clients WHERE status = 'Listo para enviar'").fetchone()['c'],
        'sent': conn.execute("SELECT COUNT(*) AS c FROM clients WHERE status = 'Enviado a Washington'").fetchone()['c'],
    }
    conn.close()
    return render_template('dashboard.html', clients=clients, stats=stats, q=q, checklist_progress=checklist_progress)


@app.route('/new', methods=['GET', 'POST'])
@login_required
def new_client():
    if request.method == 'POST':
        now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        id_file = save_upload(request.files.get('id_file'), 'id')
        passport_file = save_upload(request.files.get('passport_file'), 'passport')
        photo_file = save_upload(request.files.get('photo_file'), 'photo')

        conn = get_db_connection()
        conn.execute('''
            INSERT INTO clients (
                full_name, phone, email, passport_number, date_of_birth,
                process_type, notes, status, id_file, passport_file, photo_file,
                created_at, updated_at, service_fee, government_fee, shipping_fee,
                amount_paid, payment_method, payment_status, tracking_number,
                reference_code, check_application, check_id_copy, check_passport_copy,
                check_passport_original, check_photo, check_money_order,
                check_return_envelope, check_signed_form
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            request.form.get('full_name'),
            request.form.get('phone'),
            request.form.get('email'),
            request.form.get('passport_number'),
            request.form.get('date_of_birth'),
            request.form.get('process_type'),
            request.form.get('notes'),
            request.form.get('status') or 'Pendiente',
            id_file,
            passport_file,
            photo_file,
            now,
            now,
            to_float(request.form.get('service_fee')),
            to_float(request.form.get('government_fee')),
            to_float(request.form.get('shipping_fee')),
            to_float(request.form.get('amount_paid')),
            request.form.get('payment_method'),
            request.form.get('payment_status') or 'Pendiente',
            request.form.get('tracking_number'),
            build_reference_code(),
            checkbox_value(request.form, 'check_application'),
            checkbox_value(request.form, 'check_id_copy'),
            checkbox_value(request.form, 'check_passport_copy'),
            checkbox_value(request.form, 'check_passport_original'),
            checkbox_value(request.form, 'check_photo'),
            checkbox_value(request.form, 'check_money_order'),
            checkbox_value(request.form, 'check_return_envelope'),
            checkbox_value(request.form, 'check_signed_form'),
        ))
        conn.commit()
        conn.close()
        flash('Expediente guardado correctamente.')
        return redirect(url_for('dashboard'))

    return render_template('new_client.html')


@app.route('/client/<int:client_id>', methods=['GET', 'POST'])
@login_required
def client_detail(client_id):
    conn = get_db_connection()
    client = conn.execute('SELECT * FROM clients WHERE id = ?', (client_id,)).fetchone()

    if not client:
        conn.close()
        flash('Cliente no encontrado.')
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        id_file = client['id_file']
        passport_file = client['passport_file']
        photo_file = client['photo_file']

        new_id_file = save_upload(request.files.get('id_file'), 'id')
        new_passport_file = save_upload(request.files.get('passport_file'), 'passport')
        new_photo_file = save_upload(request.files.get('photo_file'), 'photo')

        if new_id_file:
            id_file = new_id_file
        if new_passport_file:
            passport_file = new_passport_file
        if new_photo_file:
            photo_file = new_photo_file

        now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        conn.execute('''
            UPDATE clients
            SET full_name = ?, phone = ?, email = ?, passport_number = ?,
                date_of_birth = ?, process_type = ?, notes = ?, status = ?,
                id_file = ?, passport_file = ?, photo_file = ?, updated_at = ?,
                service_fee = ?, government_fee = ?, shipping_fee = ?, amount_paid = ?,
                payment_method = ?, payment_status = ?, tracking_number = ?,
                check_application = ?, check_id_copy = ?, check_passport_copy = ?,
                check_passport_original = ?, check_photo = ?, check_money_order = ?,
                check_return_envelope = ?, check_signed_form = ?
            WHERE id = ?
        ''', (
            request.form.get('full_name'),
            request.form.get('phone'),
            request.form.get('email'),
            request.form.get('passport_number'),
            request.form.get('date_of_birth'),
            request.form.get('process_type'),
            request.form.get('notes'),
            request.form.get('status'),
            id_file,
            passport_file,
            photo_file,
            now,
            to_float(request.form.get('service_fee')),
            to_float(request.form.get('government_fee')),
            to_float(request.form.get('shipping_fee')),
            to_float(request.form.get('amount_paid')),
            request.form.get('payment_method'),
            request.form.get('payment_status') or 'Pendiente',
            request.form.get('tracking_number'),
            checkbox_value(request.form, 'check_application'),
            checkbox_value(request.form, 'check_id_copy'),
            checkbox_value(request.form, 'check_passport_copy'),
            checkbox_value(request.form, 'check_passport_original'),
            checkbox_value(request.form, 'check_photo'),
            checkbox_value(request.form, 'check_money_order'),
            checkbox_value(request.form, 'check_return_envelope'),
            checkbox_value(request.form, 'check_signed_form'),
            client_id,
        ))
        conn.commit()
        conn.close()
        flash('Expediente actualizado.')
        return redirect(url_for('client_detail', client_id=client_id))

    conn.close()
    return render_template('client_detail.html', client=client, checklist_progress=checklist_progress, total_due=total_due)


@app.route('/client/<int:client_id>/receipt')
@login_required
def receipt(client_id):
    conn = get_db_connection()
    client = conn.execute('SELECT * FROM clients WHERE id = ?', (client_id,)).fetchone()
    conn.close()
    if not client:
        abort(404)
    balance = round(total_due(client) - to_float(client['amount_paid']), 2)
    return render_template('receipt.html', client=client, total_due=total_due, balance=balance)


@app.route('/client/<int:client_id>/checklist')
@login_required
def checklist(client_id):
    conn = get_db_connection()
    client = conn.execute('SELECT * FROM clients WHERE id = ?', (client_id,)).fetchone()
    conn.close()
    if not client:
        abort(404)
    return render_template('checklist.html', client=client, checklist_progress=checklist_progress)


@app.route('/uploads/<path:filename>')
@login_required
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


@app.route('/delete/<int:client_id>', methods=['POST'])
@login_required
def delete_client(client_id):
    conn = get_db_connection()
    client = conn.execute('SELECT * FROM clients WHERE id = ?', (client_id,)).fetchone()
    if client:
        for key in ['id_file', 'passport_file', 'photo_file']:
            fname = client[key]
            if fname:
                path = os.path.join(app.config['UPLOAD_FOLDER'], fname)
                if os.path.exists(path):
                    try:
                        os.remove(path)
                    except OSError:
                        pass
        conn.execute('DELETE FROM clients WHERE id = ?', (client_id,))
        conn.commit()
        flash('Expediente eliminado.')
    conn.close()
    return redirect(url_for('dashboard'))


if __name__ == '__main__':
    init_db()
    app.run(debug=True)
