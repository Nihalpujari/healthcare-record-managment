from flask import Flask, flash, render_template, request, redirect, url_for, session
from flask_mysqldb import MySQL
from flask_bcrypt import Bcrypt
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user

app = Flask(__name__)
app.secret_key = 'your_secret_key'

# MySQL Configuration
app.config['MYSQL_HOST'] = '***'
app.config['MYSQL_USER'] = '*'
app.config['MYSQL_PASSWORD'] = '*'
app.config['MYSQL_DB'] = 'healthcare'

mysql = MySQL(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'


class User(UserMixin):
    def __init__(self, id, username, role, contact=None):
        self.id = id
        self.username = username
        self.role = role
        self.contact = contact


@login_manager.user_loader
def load_user(user_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT u.id, u.username, u.role, p.contact FROM users u LEFT JOIN patients p ON u.id = p.user_id WHERE u.id = %s", (user_id,))
    user = cur.fetchone()
    cur.close()
    if user:
        return User(id=user[0], username=user[1], role=user[2], contact=user[3])
    return None


@app.route('/')
def home():
    return render_template('index.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        name = request.form['name']
        age = request.form['age']
        gender = request.form['gender']
        contact = request.form['contact']
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')

        cur = mysql.connection.cursor()
        cur.execute("INSERT INTO users (username, password, role) VALUES (%s, %s, 'patient')", (username, hashed_password))
        mysql.connection.commit()
        user_id = cur.lastrowid

        cur.execute("INSERT INTO patients (user_id, name, age, gender, contact) VALUES (%s, %s, %s, %s, %s)", (user_id, name, age, gender, contact))
        mysql.connection.commit()
        cur.close()

        return redirect(url_for('login'))

    return render_template('register.html')


@app.route('/register_manager', methods=['GET', 'POST'])
def register_manager():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        name = request.form['name']
        contact = request.form['contact']

        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')

        try:
            cur = mysql.connection.cursor()

            # Insert into users table
            cur.execute(
                "INSERT INTO users (username, password, role) VALUES (%s, %s, 'manager')",
                (username, hashed_password)
            )
            mysql.connection.commit()
            user_id = cur.lastrowid  # Get the inserted user ID

            # Insert into managers table
            cur.execute(
                "INSERT INTO managers (user_id, name, contact) VALUES (%s, %s, %s)",
                (user_id, name, contact)
            )
            mysql.connection.commit()
            cur.close()

            flash('Manager registered successfully!', 'success')
            return redirect(url_for('login'))

        except Exception as e:
            mysql.connection.rollback()
            flash(f"Error: {str(e)}", 'danger')

    return render_template('register_manager.html')

@app.route('/register_doctor', methods=['GET', 'POST'])
def register_doctor():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        name = request.form['name']
        specialty = request.form['specialty']
        contact = request.form['contact']

        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')

        try:
            cur = mysql.connection.cursor()

            # Insert into users table
            cur.execute(
                "INSERT INTO users (username, password, role) VALUES (%s, %s, 'doctor')",
                (username, hashed_password)
            )
            mysql.connection.commit()
            user_id = cur.lastrowid  # Get the inserted user ID

            # Insert into doctors table
            cur.execute(
                "INSERT INTO doctors (user_id, name, specialty, contact) VALUES (%s, %s, %s, %s)",
                (user_id, name, specialty, contact)
            )
            mysql.connection.commit()
            cur.close()

            flash('Doctor registered successfully!', 'success')
            return redirect(url_for('login'))

        except Exception as e:
            mysql.connection.rollback()
            flash(f"Error: {str(e)}", 'danger')

    return render_template('register_doctor.html')



@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        role = request.form['role']
        cur = mysql.connection.cursor()
        cur.execute("SELECT id, username, password, role FROM users WHERE username = %s AND role = %s", (username, role))
        user = cur.fetchone()
        cur.close()

        if user and bcrypt.check_password_hash(user[2], password):
            login_user(User(id=user[0], username=user[1], role=user[3]))
            return redirect(url_for('dashboard'))

        flash('Invalid credentials!', 'danger')

    return render_template('login.html')


@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('home'))


@app.route('/dashboard')
@login_required
def dashboard():
    if current_user.role == 'patient':
        return render_template('dashboard.html', username=current_user.username)
    elif current_user.role == 'doctor':
        cur = mysql.connection.cursor()
        cur.execute("SELECT name, date_time FROM appointments WHERE doctor_name = %s", (current_user.username,))
        appointments = cur.fetchall()
        cur.close()
        return render_template('doctor_dashboard.html', username=current_user.username, appointments=appointments)
    elif current_user.role == 'manager':
        return render_template('manager_dashboard.html', username=current_user.username)
    elif current_user.role == 'admin':
        return f"Welcome {current_user.username}, You are logged in as an Admin."
    else:
        return "Unauthorized Access"


@app.route('/book_appointment', methods=['GET', 'POST'])
@login_required
def book_appointment():
    if request.method == 'POST':
        name = request.form['name']
        age = request.form['age']
        sex = request.form['sex']
        doctor_name = request.form['doctor_name']
        date_time = request.form['date_time']

        cur = mysql.connection.cursor()
        cur.execute("INSERT INTO appointments (name, age, sex, doctor_name, date_time, user_id) VALUES (%s, %s, %s, %s, %s, %s)",
                    (name, age, sex, doctor_name, date_time, current_user.id))
        mysql.connection.commit()
        cur.close()
        return redirect(url_for('view_appointments'))

    return render_template('book_appointment.html')


@app.route('/view_appointments')
@login_required
def view_appointments():
    cur = mysql.connection.cursor()
    cur.execute("SELECT name, doctor_name, date_time FROM appointments WHERE user_id = %s", (current_user.id,))
    appointments = cur.fetchall()
    cur.close()
    return render_template('view_appointments.html', appointments=appointments)


@app.route('/view_all_patients')
@login_required
def view_all_patients():
    if current_user.role != 'manager':
        return "Unauthorized Access", 403

    cur = mysql.connection.cursor()
    cur.execute("SELECT p.id, p.name, p.age, p.gender, p.contact, u.username FROM patients p JOIN users u ON p.user_id = u.id")
    patients = cur.fetchall()
    cur.close()

    return render_template('view_all_patients.html', patients=patients)


@app.route('/view_all_appointments')
@login_required
def view_all_appointments():
    if current_user.role != 'manager':
        return "Unauthorized Access", 403

    cur = mysql.connection.cursor()
    cur.execute("SELECT id, name, age, sex, doctor_name, date_time FROM appointments")
    appointments = cur.fetchall()
    cur.close()

    return render_template('view_all_appointments.html', appointments=appointments)


@app.route('/manage_medical_records', methods=['GET', 'POST'])
@login_required
def manage_medical_records():
    if current_user.role != 'manager':
        return "Unauthorized Access", 403

    cur = mysql.connection.cursor()

    if request.method == 'POST':
        name = request.form['name']
        age = request.form['age']
        phone_number = request.form['phone_number']
        sex = request.form['sex']
        medical_record = request.form['medical_record']
        prescription = request.form['prescription']
        doctor_name = request.form['doctor_name']
        date = request.form['date']
        contact = request.form['contact']

        cur.execute("""
            INSERT INTO medical_records 
            (name, age, phone_number, sex, medical_record, prescription, doctor_name, date, contact) 
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (name, age, phone_number, sex, medical_record, prescription, doctor_name, date, contact))
        mysql.connection.commit()

    cur.execute("SELECT id, name, age, phone_number, sex, medical_record, prescription, doctor_name, date, contact FROM medical_records")
    records = cur.fetchall()
    cur.close()

    return render_template('manage_medical_records.html', records=records)


@app.route('/delete_record/<int:record_id>', methods=['POST'])
@login_required
def delete_record(record_id):
    if current_user.role != 'manager':
        return "Unauthorized Access", 403

    cur = mysql.connection.cursor()
    cur.execute("DELETE FROM medical_records WHERE id = %s", (record_id,))
    mysql.connection.commit()
    cur.close()
    return redirect(url_for('manage_medical_records'))

@app.route('/edit_record/<int:record_id>', methods=['GET', 'POST'])
@login_required
def edit_record(record_id):
    cursor = mysql.connection.cursor()
    if request.method == 'POST':
        name = request.form['name']
        age = request.form['age']
        phone_number = request.form['phone_number']
        sex = request.form['sex']
        medical_record = request.form['medical_record']
        prescription = request.form['prescription']
        doctor_name = request.form['doctor_name']
        date = request.form['date']
        contact = request.form['contact']

        cursor.execute("""
            UPDATE medical_records 
            SET name=%s, age=%s, phone_number=%s, sex=%s, medical_record=%s, prescription=%s, doctor_name=%s, date=%s, contact=%s 
            WHERE id=%s
        """, (name, age, phone_number, sex, medical_record, prescription, doctor_name, date, contact, record_id))
        mysql.connection.commit()
        cursor.close()
        flash('Record updated successfully!', 'success')
        return redirect(url_for('manage_medical_records'))
    
    cursor.execute('SELECT * FROM medical_records WHERE id = %s', (record_id,))
    record = cursor.fetchone()
    cursor.close()
    return render_template('edit_record.html', record=record)

@app.route('/delete_appointment/<int:appointment_id>', methods=['POST'])
@login_required
def delete_appointment(appointment_id):
    if current_user.role != 'manager':
        return "Unauthorized Access", 403

    cur = mysql.connection.cursor()
    cur.execute("DELETE FROM appointments WHERE id = %s", (appointment_id,))
    mysql.connection.commit()
    cur.close()
    flash('Appointment deleted successfully!', 'success')
    return redirect(url_for('view_all_appointments'))


@app.route('/view_records')
@login_required
def view_records():
    cur = mysql.connection.cursor()
    
    if current_user.role == 'patient':
        # Show only this patient's records based on their name
        cur.execute("SELECT * FROM medical_records WHERE name = %s", (current_user.username,))
    elif current_user.role in ['doctor', 'manager', 'admin']:
        # Allow other roles to view all records (optional)
        cur.execute("SELECT * FROM medical_records")
    else:
        return "Unauthorized Access", 403

    records = cur.fetchall()
    cur.close()
    return render_template('view_records.html', records=records)

if __name__ == '__main__':
    app.run(debug=True)
