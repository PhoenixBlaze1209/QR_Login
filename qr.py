from flask import Flask, render_template, request, redirect, url_for, send_file, jsonify, session
import pymysql
import qrcode
import io
import secrets
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'sikret'  

DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '',
    'db': 'gratis_qr',
    'cursorclass': pymysql.cursors.DictCursor,
    'charset': 'utf8mb4'
}
BASE_URL = 'http://localhost:5000'


def get_conn():
    return pymysql.connect(**DB_CONFIG)


@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        fullname = request.form.get('fullname')
        email = request.form.get('email')

        if not fullname or not email:
            return render_template('register.html', error='Fullname and email are required.')

        token = secrets.token_urlsafe(24)

        conn = get_conn()
        try:
            with conn.cursor() as cur:
                sql = "INSERT INTO users (fullname, email, token) VALUES (%s, %s, %s)"
                cur.execute(sql, (fullname, email, token)) 
            conn.commit()
        except pymysql.err.IntegrityError:
            conn.rollback()
            return render_template('register.html', error='Email already registered.')
        finally:
            conn.close()

        validation_url = f"{BASE_URL}/login_qr?token={token}"
        img = qrcode.make(validation_url)
        buf = io.BytesIO()
        img.save(buf, format='PNG')
        buf.seek(0)

        return send_file(buf, mimetype='image/png', as_attachment=False, download_name='login_qr.png')

    return render_template('register.html')


# --- QR Login Route ---
@app.route('/login_qr', methods=['GET'])
def login_qr():
    token = request.args.get('token')
    if not token:
        return "Invalid QR Code (no token)", 400

    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, fullname FROM users WHERE token=%s", (token,))
            user = cur.fetchone()

            if not user:
                return "Invalid QR Code (token not found)", 404

            # Create session
            session['user_id'] = user['id']
            session['fullname'] = user['fullname']

            # Update last_login
            cur.execute("UPDATE users SET last_login=%s WHERE id=%s", (datetime.now(), user['id']))
            conn.commit()

            return redirect(url_for('dashboard'))
    finally:
        conn.close()
@app.route('/login')
def login():
    # show QR scanner login page
    return render_template('login.html')

app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))


# --- Protected Dashboard ---
@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('index'))
    return render_template('dashboard.html', fullname=session['fullname'])


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))


if __name__ == '__main__':
    app.run(debug=True)
