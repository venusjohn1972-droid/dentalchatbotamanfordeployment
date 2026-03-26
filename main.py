from flask import Flask, render_template, request, jsonify, session, redirect, url_for
import os
import sqlite3
from datetime import datetime, timedelta
import requests
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

print("DEBUG: Environment loaded")
print(f"DEBUG: AI_SERVICE from env: {os.getenv('AI_SERVICE')}")
print(f"DEBUG: ANTHROPIC_API_KEY exists: {bool(os.getenv('ANTHROPIC_API_KEY'))}")

DB_FILE = 'users.db'
APPOINTMENTS_DB = 'appointments.db'

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    password TEXT NOT NULL
                )''')
    conn.commit()
    conn.close()

def init_appointments_db():
    conn = sqlite3.connect(APPOINTMENTS_DB)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS appointments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL,
                    date TEXT NOT NULL,
                    time TEXT NOT NULL,
                    service TEXT NOT NULL,
                    status TEXT DEFAULT 'pending',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )''')
    conn.commit()
    conn.close()

def load_users():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('SELECT username, password FROM users')
    users = {row[0]: row[1] for row in c.fetchall()}
    conn.close()
    return users

# AI Service Configuration
CHATLY_API_KEY = os.getenv('CHATLY_API_KEY')
CHATLY_API_URL = os.getenv('CHATLY_API_URL', 'https://api.chatlyai.app/v1/chat')  # Default URL, update if different

# Choose AI service: 'claude', 'chatly', or 'simple'
AI_SERVICE = os.getenv('AI_SERVICE', 'claude')  # Set to 'chatly' to use ChatlyAI
CLAUDE_MODEL = os.getenv('CLAUDE_MODEL', 'claude-haiku-4-5-20251001')

# Admin credentials for the protected appointments dashboard
ADMIN_USERNAME = os.getenv('ADMIN_USERNAME', 'admin')
ADMIN_PASSWORD = os.getenv('ADMIN_PASSWORD', 'admin123')

print(f"DEBUG: Global AI_SERVICE = {AI_SERVICE}")
print(f"DEBUG: Global Claude key exists = {bool(os.getenv('ANTHROPIC_API_KEY') or os.getenv('CLAUDE_API_KEY'))}")
print(f"DEBUG: Claude model = {CLAUDE_MODEL}")

app = Flask(__name__)
app.secret_key = 'your_secret_key_here'  # Change this to a random secret key

init_db()
init_appointments_db()
users = load_users()

def save_user(username, password):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    try:
        c.execute('INSERT INTO users (username, password) VALUES (?, ?)', (username, password))
        conn.commit()
        success = True
    except sqlite3.IntegrityError:
        success = False
    conn.close()
    return success

def save_appointment(username, date, time, service):
    conn = sqlite3.connect(APPOINTMENTS_DB)
    c = conn.cursor()
    c.execute('INSERT INTO appointments (username, date, time, service) VALUES (?, ?, ?, ?)',
              (username, date, time, service))
    conn.commit()
    conn.close()

def is_slot_available(date, time):
    start_time = datetime.strptime(time, '%H:%M')
    end_time = start_time + timedelta(hours=1)
    
    conn = sqlite3.connect(APPOINTMENTS_DB)
    c = conn.cursor()
    c.execute('SELECT time FROM appointments WHERE date = ?', (date,))
    booked_times = c.fetchall()
    conn.close()
    
    for (booked_time,) in booked_times:
        booked_start = datetime.strptime(booked_time, '%H:%M')
        booked_end = booked_start + timedelta(hours=1)
        if not (end_time <= booked_start or start_time >= booked_end):
            return False
    return True

def get_available_slots(date):
    slots = ['09:00', '10:00', '11:00', '12:00', '13:00', '14:00', '15:00', '16:00']
    available = []
    for slot in slots:
        if is_slot_available(date, slot):
            available.append(slot)
    return available

def get_user_appointments(username):
    conn = sqlite3.connect(APPOINTMENTS_DB)
    c = conn.cursor()
    c.execute('SELECT id, date, time, service, status FROM appointments WHERE username = ? ORDER BY date, time',
              (username,))
    appointments = c.fetchall()
    conn.close()
    return appointments

def get_all_appointments():
    conn = sqlite3.connect(APPOINTMENTS_DB)
    c = conn.cursor()
    c.execute('SELECT id, username, date, time, service, status, created_at FROM appointments ORDER BY date, time')
    appointments = c.fetchall()
    conn.close()
    return appointments

# Simple chatbot responses for dental queries
def get_claude_api_key():
    # Support both key names used in the wild.
    return (os.getenv('ANTHROPIC_API_KEY') or os.getenv('CLAUDE_API_KEY') or '').strip() or None


def get_chatbot_response(message):
    claude_api_key = get_claude_api_key()
    print(f"DEBUG: AI_SERVICE = {AI_SERVICE}, Claude key exists = {bool(claude_api_key)}")
    if AI_SERVICE == 'chatly' and CHATLY_API_KEY:
        return get_chatly_response(message)
    elif AI_SERVICE == 'claude' and claude_api_key:
        print("DEBUG: Using Claude AI")
        return get_claude_response(message, claude_api_key)
    else:
        print("DEBUG: Using simple response")
        return get_simple_response(message)

def get_chatly_response(message):
    try:
        headers = {
            'Authorization': f'Bearer {CHATLY_API_KEY}',
            'Content-Type': 'application/json'
        }
        data = {
            'message': message,
            'system': 'You are a helpful dental assistant chatbot. Provide friendly, accurate information about dental care, appointments, and services. Keep responses concise and professional.'
        }
        response = requests.post(CHATLY_API_URL, json=data, headers=headers, timeout=10)
        response.raise_for_status()
        result = response.json()
        return result.get('response', result.get('message', 'Sorry, I couldn\'t process your request.'))
    except Exception as e:
        print(f"ChatlyAI API error: {e}")
        return get_simple_response(message)

def get_claude_response(message, api_key):
    try:
        print("DEBUG: Attempting Claude API call")
        import anthropic
        client = anthropic.Anthropic(api_key=api_key)
        response = client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=150,
            system="You are a helpful dental assistant chatbot. Provide friendly, accurate information about dental care, appointments, and services. Keep responses concise and professional.",
            messages=[
                {"role": "user", "content": message}
            ]
        )
        print("DEBUG: Claude API call successful")
        return response.content[0].text
    except Exception as e:
        print(f"DEBUG: Claude API error: {e}")
        return "I am having trouble connecting to Claude right now. Please check your API key/model configuration, or try again in a moment."

def get_simple_response(message):
    message = message.lower()
    if "pain" in message or "hurt" in message:
        return "If you're experiencing dental pain, please contact us immediately for emergency care."
    elif "cleaning" in message:
        return "Regular dental cleanings are recommended every 6 months. Schedule yours today!"
    elif "hours" in message:
        return "Our office hours are Monday-Friday 9AM-5PM, Saturday 8AM-2PM."
    else:
        return "Thank you for your message. How can we help you with your dental needs today?"

@app.route('/')
def home():
    logged_in = session.get('logged_in')
    username = session.get('username')
    appointments = []
    if logged_in:
        appointments = get_user_appointments(username)
    from datetime import date
    today = date.today().isoformat()
    return render_template('index.html', logged_in=logged_in, username=username, appointments=appointments, today=today)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        if username in users and users[username] == password:
            session['logged_in'] = True
            session['username'] = username
            return redirect(url_for('home'))
        else:
            return render_template('login.html', error='Invalid credentials')
    return render_template('login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        if password != confirm_password:
            return render_template('signup.html', error='Passwords do not match')
        if username in users:
            return render_template('signup.html', error='Username already exists')
        if save_user(username, password):
            users[username] = password  # Update in-memory dict
            return redirect(url_for('login'))
        else:
            return render_template('signup.html', error='Username already exists')
    return render_template('signup.html')

@app.route('/logout')
def logout():
    session.pop('logged_in', None)
    session.pop('username', None)
    return redirect(url_for('login'))

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session['admin_logged_in'] = True
            return redirect(url_for('admin_appointments'))
        return render_template('admin_login.html', error='Invalid admin credentials')

    return render_template('admin_login.html')

@app.route('/admin')
def admin_home():
    if session.get('admin_logged_in'):
        return redirect(url_for('admin_appointments'))
    return redirect(url_for('admin_login'))

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    return redirect(url_for('admin_login'))

@app.route('/admin/appointments')
def admin_appointments():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))

    appointments = get_all_appointments()
    return render_template('admin_appointments.html', appointments=appointments)

@app.route('/chat', methods=['POST'])
def chat():
    logged_in = session.get('logged_in', False)
    data = request.get_json()
    user_message = data.get('message', '')
    
    # Check for booking state
    booking_state = session.get('booking_state', 'none')
    
    if booking_state == 'none':
        response = get_chatbot_response(user_message)
        # Check if user wants to book
        if any(word in user_message.lower() for word in ['book', 'appointment', 'schedule']):
            if logged_in:
                session['booking_state'] = 'confirm_booking'
                response += "\n\nWould you like me to help you book an appointment right now? Reply 'yes' to start."
            else:
                response += "\n\nYou can ask general dental questions here, but please log in before booking an appointment."
    elif booking_state == 'confirm_booking':
        if user_message.lower() in ['yes', 'y', 'sure', 'ok']:
            session['booking_state'] = 'ask_date'
            response = "Great! Let's book your appointment. What date would you like? Please enter in YYYY-MM-DD format (e.g., 2026-03-20)."
        else:
            session['booking_state'] = 'none'
            response = "No problem! How else can I help you with your dental needs?"
    elif booking_state == 'ask_date':
        # Validate date format
        try:
            from datetime import datetime
            date_obj = datetime.strptime(user_message.strip(), '%Y-%m-%d')
            if date_obj.date() < datetime.now().date():
                response = "Please choose a future date. What date would you like?"
            else:
                session['booking_date'] = user_message.strip()
                session['booking_state'] = 'ask_time'
                available_slots = get_available_slots(user_message.strip())
                if available_slots:
                    response = f"Available times for {user_message.strip()}: {', '.join(available_slots)}. Which time would you prefer?"
                else:
                    response = "Sorry, no slots available for that date. Please choose another date."
                    session['booking_state'] = 'ask_date'
        except ValueError:
            response = "Please enter the date in YYYY-MM-DD format (e.g., 2026-03-20)."
    elif booking_state == 'ask_time':
        date = session.get('booking_date')
        available_slots = get_available_slots(date)
        if user_message.strip() in available_slots:
            session['booking_time'] = user_message.strip()
            session['booking_state'] = 'ask_service'
            response = "What service would you like? Options: General Dentistry, Cosmetic Dentistry, Emergency Care, Orthodontics, Cleaning."
        else:
            response = f"Please choose from available times: {', '.join(available_slots)}."
    elif booking_state == 'ask_service':
        services = ['General Dentistry', 'Cosmetic Dentistry', 'Emergency Care', 'Orthodontics', 'Cleaning']
        if user_message.strip() in services:
            if not logged_in:
                session['booking_state'] = 'none'
                return jsonify({'response': 'Please log in before booking an appointment.'})

            # Book the appointment
            username = session['username']
            date = session['booking_date']
            time = session['booking_time']
            service = user_message.strip()
            
            if is_slot_available(date, time):
                save_appointment(username, date, time, service)
                response = f"Perfect! Your {service} appointment has been booked for {date} at {time}. We'll see you then!"
                session['booking_state'] = 'none'
                # Clear booking data
                session.pop('booking_date', None)
                session.pop('booking_time', None)
            else:
                response = "Sorry, that slot is no longer available. Let's start over. What date would you like?"
                session['booking_state'] = 'ask_date'
        else:
            response = f"Please choose from: {', '.join(services)}."
    else:
        response = get_chatbot_response(user_message)
        session['booking_state'] = 'none'
    
    return jsonify({'response': response})

@app.route('/book_appointment', methods=['POST'])
def book_appointment():
    if not session.get('logged_in'):
        return jsonify({'success': False, 'message': 'Please log in to book an appointment.'})
    
    username = session['username']
    date = request.form['date']
    time = request.form['time']
    service = request.form['service']
    
    if not is_slot_available(date, time):
        return jsonify({'success': False, 'message': 'This time slot is not available. Please choose another time.'})
    
    save_appointment(username, date, time, service)
    return jsonify({'success': True, 'message': 'Appointment booked successfully!'})

@app.route('/get_available_slots', methods=['POST'])
def get_available_slots_route():
    if not session.get('logged_in'):
        return jsonify({'slots': []})
    
    date = request.form['date']
    slots = get_available_slots(date)
    return jsonify({'slots': slots})

# Initialize databases
init_db()
if __name__ == "__main__":
    app.run(debug=True)

