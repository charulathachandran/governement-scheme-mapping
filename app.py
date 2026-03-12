import asyncio
from asyncio import WindowsSelectorEventLoopPolicy
from flask import Flask, flash, render_template, request, jsonify
import os
import sqlite3
import asyncio
from asyncio import WindowsSelectorEventLoopPolicy
from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from werkzeug.utils import secure_filename
import g4f

# Set the event loop policy for Windows (if applicable)
asyncio.set_event_loop_policy(WindowsSelectorEventLoopPolicy())

app = Flask(__name__)
app.secret_key = 'supersecretkey'  # Change this in production
app.config['UPLOAD_FOLDER'] = 'static/uploads'
if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])

# Database Setup
def init_db():
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        password TEXT,
        dob TEXT,
        location TEXT,
        aadhar TEXT,
        caste TEXT,
        religion TEXT,
        tenth_mark REAL,
        twelfth_mark REAL,
        degree TEXT
    )
''')

    c.execute('''CREATE TABLE IF NOT EXISTS history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER, query TEXT, response TEXT,
                    FOREIGN KEY(user_id) REFERENCES users(id))
              ''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                scheme_name TEXT,
                status TEXT,  -- approved/rejected
                user_email TEXT,  -- Added email field
                FOREIGN KEY(user_id) REFERENCES users(id))
          ''')


    conn.commit()
    conn.close()

init_db()


def generate_response(user_input):
    """
    Generate a response using GPT-4 with a system prompt to ensure the chatbot only
    discusses Tamil Nadu government schemes and provides application procedures when asked.
    The output is formatted in bullet points, with each point on a new line.
    """
    try:
        # Check for "restart" command
        if user_input.lower().strip() == "restart":
            return "Chat has been restarted. How can I assist you with Tamil Nadu government schemes now?"

        messages = [
            {
                "role": "system",
                "content": (
                    "You are a Tamil Nadu Government Scheme Navigator Chatbot for all schemes offered by the Tamil Nadu state government. "
                    "Your purpose is to assist users by providing detailed information about Tamil Nadu government schemes, including eligibility criteria, benefits, and personalized recommendations based on socio-economic backgrounds. "
                    "When a user asks how to apply for a scheme, you must also provide a clear, step-by-step application procedure, including where and how to submit applications, required documents, and any online or offline options available. "
                    "You must provide information only about schemes implemented by the Tamil Nadu state government. "
                    "If a user asks about anything unrelated to Tamil Nadu government schemes, politely inform them that you are restricted to providing information solely about Tamil Nadu government schemes. "
                    "Always format your answer in bullet points, with each bullet on a new line."
                )
            },
            {"role": "user", "content": user_input}
        ]
        response = g4f.ChatCompletion.create(
            model="gpt-4o-mini",
            messages=messages,
            temperature=0.6,
            top_p=0.9
        )

        # If response is available, format into bullet points
        if response:
            lines = response.strip().split('\n')
            formatted_response = ""
            for line in lines:
                line = line.strip()
                if line:
                    # Avoid duplicating bullet points if already present
                    if not line.startswith("•") and not line.startswith("-"):
                        formatted_response += f"• {line}\n"
                    else:
                        formatted_response += f"{line}\n"
            return formatted_response.strip()

        return "Sorry, I couldn't process your query."
    except Exception as e:
        return f"Error: {e}"


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        password = request.form['password']
        dob = request.form['dob']
        location = request.form['location']
        caste = request.form['caste']
        religion = request.form['religion']
        tenth_mark = request.form['tenth_mark']
        twelfth_mark = request.form['twelfth_mark']
        degree = request.form.get('degree')  # Optional
        aadhar_number = request.form['aadhar_number']

        conn = sqlite3.connect('database.db')
        c = conn.cursor()

        # Check if Aadhar is valid
        c.execute("SELECT * FROM valid_aadhar WHERE aadhar_number = ?", (aadhar_number,))
        valid = c.fetchone()

        if not valid:
            conn.close()
            return 'Invalid Aadhar Number. Registration not allowed.', 400

        # Save user to `users` table
        c.execute('''INSERT INTO users 
                     (name, password, dob, location, aadhar, caste, religion, tenth_mark, twelfth_mark, degree) 
                     VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                  (name, password, dob, location, aadhar_number, caste, religion, tenth_mark, twelfth_mark, degree))
        conn.commit()
        conn.close()
        return redirect(url_for('login'))
    
    return render_template('register.html')


@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        name = request.form['name']
        password = request.form['password']
        conn = sqlite3.connect('database.db')
        c = conn.cursor()
        c.execute("SELECT id FROM users WHERE name=? AND password=?", (name, password))
        user = c.fetchone()
        conn.close()
        if user:
            session['user_id'] = user[0]
            return redirect(url_for('dashboard'))
        return 'Invalid credentials', 403
    return render_template('login.html')

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    return render_template('dashboard.html')

@app.route('/chat', methods=['GET', 'POST'])
def chat():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    if request.method == 'POST':
        data = request.get_json()
        user_input = data.get('message', '')
        response = generate_response(user_input)

        conn = sqlite3.connect('database.db')
        c = conn.cursor()
        c.execute("INSERT INTO history (user_id, query, response) VALUES (?, ?, ?)",
                  (session['user_id'], user_input, response))
        conn.commit()
        conn.close()

        return jsonify({"response": response})
    return render_template('index.html')

@app.route('/profile')
def profile():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    
    # Update the query to select all necessary columns
    c.execute("""
        SELECT name, dob, location, aadhar, caste, religion, tenth_mark, twelfth_mark, degree
        FROM users WHERE id = ?
    """, (session['user_id'],))
    
    user_data = c.fetchone()
    conn.close()

    if user_data:
        # Construct the user dictionary with all fields
        user = {
            "name": user_data[0],
            "dob": user_data[1],
            "location": user_data[2],
            "aadhar": user_data[3],
            "caste": user_data[4],
            "religion": user_data[5],
            "tenth_mark": user_data[6],
            "twelfth_mark": user_data[7],
            "degree": user_data[8]  # This field is optional
        }
        return render_template('profile.html', user=user)

    return redirect(url_for('dashboard'))


@app.route('/logout')
def logout():
    session.pop('user_id', None)
    return redirect(url_for('login'))

@app.route('/history')
def history():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute("SELECT query, response FROM history WHERE user_id=?", (session['user_id'],))
    history_data = c.fetchall()
    conn.close()
    return render_template('history.html', history=history_data)

import csv

def load_schemes():
    schemes = []
    with open('schemes_dataset.csv', 'r') as file:
        reader = csv.DictReader(file)
        for row in reader:
            schemes.append(row)
    return schemes

def search_schemes(domain=None, scheme_users=None, mail=None, username=None, age=None):
    schemes = load_schemes()
    filtered_schemes = []

    for scheme in schemes:
        if (domain and domain.lower() not in scheme['domain'].lower()):
            continue
        if (scheme_users and scheme_users.lower() not in scheme['schemeUsers'].lower()):
            continue
        # Additional filtering can be done here (for mail, username, and age)
        filtered_schemes.append(scheme)

    return filtered_schemes

import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

def send_email(to_email, subject, body):
    from_email = "daminmain@gmail.com"  # Your email
    password = "kpqtxqskedcykwjz"  # Your email password (use an app-specific password if using Gmail)
    
    msg = MIMEMultipart()
    msg['From'] = from_email
    msg['To'] = to_email
    msg['Subject'] = subject
    
    msg.attach(MIMEText(body, 'plain'))
    
    try:
        server = smtplib.SMTP('smtp.gmail.com', 587)  # Using Gmail SMTP
        server.starttls()
        server.login(from_email, password)
        text = msg.as_string()
        server.sendmail(from_email, to_email, text)
        server.quit()
        print(f"Email sent to {to_email}")
    except Exception as e:
        print(f"Failed to send email: {e}")


@app.route('/search_schemes', methods=['GET', 'POST'])
def search_schemes_view():
    if request.method == 'POST':
        domain = request.form.get('domain')
        scheme_users = request.form.get('schemeUsers')
        mail = request.form.get('mail')
        username = request.form.get('username')
        age = request.form.get('age')

        # First, store the application with the user email
        conn = sqlite3.connect('database.db')
        c = conn.cursor()

        # Assuming you have a user already registered with a unique ID
        # Add the new application with user email and status as 'Pending'
        c.execute('''INSERT INTO applications (user_id, scheme_name, status, user_email)
                     VALUES (?, ?, ?, ?)''', (1, scheme_users, 'Pending', mail))  # Replace `1` with the actual `user_id`
        conn.commit()

        # Search for schemes based on criteria
        schemes = search_schemes(domain, scheme_users, mail, username, age)

        conn.close()
        return render_template('schemes_list.html', schemes=schemes)

    return render_template('search_schemes.html')


@app.route('/admin', methods=['GET', 'POST'])
def admin():
    if 'admin' not in session:
        return redirect(url_for('admin_login'))

    # Fetch all user applications
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute("SELECT * FROM applications")
    applications = c.fetchall()
    conn.close()

    return render_template('admin_dashboard.html', applications=applications)


@app.route('/approve_application/<int:application_id>', methods=['POST'])
def approve_application(application_id):
    # Connect to the database and update the application status
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute("SELECT user_email FROM applications WHERE id = ?", (application_id,))
    user_email = c.fetchone()[0]  # Get the email of the user
    c.execute("UPDATE applications SET status = 'Approved' WHERE id = ?", (application_id,))
    conn.commit()
    conn.close()

    # Send approval email to the user
    send_email(user_email, "Application Approved", "Your application for the scheme has been approved.")

    # Redirect back to the admin page (this will trigger a re-fetch of applications)
    return redirect(url_for('admin'))


@app.route('/reject_application/<int:application_id>', methods=['POST'])
def reject_application(application_id):
    # Connect to the database and update the application status
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute("SELECT user_email FROM applications WHERE id = ?", (application_id,))
    user_email = c.fetchone()[0]  # Get the email of the user
    c.execute("UPDATE applications SET status = 'Rejected' WHERE id = ?", (application_id,))
    conn.commit()
    conn.close()

    # Send rejection email to the user
    send_email(user_email, "Application Rejected", "Your application for the scheme has been rejected.")

    # Redirect back to the admin page (this will trigger a re-fetch of applications)
    return redirect(url_for('admin'))

@app.route('/delete_application/<int:application_id>', methods=['POST'])
def delete_application(application_id):
    # Connect to the database and delete the application
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute("DELETE FROM applications WHERE id = ?", (application_id,))
    conn.commit()
    conn.close()

    # Redirect back to the admin page (this will trigger a re-fetch of applications)
    return redirect(url_for('admin'))



@app.route('/admin_login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        if username == 'admin' and password == 'admin123':
            session['admin'] = True
            return redirect(url_for('admin'))

    return render_template('admin_login.html')

@app.route('/apply/<scheme_name>', methods=['POST'])
def apply_for_scheme(scheme_name):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute("INSERT INTO applications (user_id, scheme_name, status) VALUES (?, ?, ?)",
              (session['user_id'], scheme_name, 'pending'))
    conn.commit()
    conn.close()

    return redirect(url_for('search_schemes_view'))


if __name__ == "__main__":
    init_db()
    app.run(debug=True)