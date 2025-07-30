from flask import Flask, render_template,request, redirect, url_for
from sqlalchemy.exc import IntegrityError
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash
import os
from datetime import datetime
from werkzeug.security import check_password_hash


db = SQLAlchemy()

def create_app():
    app = Flask(__name__)
    app.config['SECRET_KEY'] = 'easy park'
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///ParkNGo.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['UPLOAD_FOLDER'] = os.path.join('static/uploads')
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    db.init_app(app)
    return app

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(50), unique=True, nullable=False)
    fullname = db.Column(db.String(50), nullable=False)
    address = db.Column(db.String(100), nullable=False)
    pincode = db.Column(db.String(10), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)

    bookings = db.relationship('Booking', back_populates='user', cascade='all, delete-orphan')
    slots = db.relationship('ParkingSlot', back_populates='user', cascade='all, delete-orphan')

class ParkingLocation(db.Model):
    __tablename__ = 'parking_locations'
    id = db.Column(db.Integer, primary_key=True)
    primary_location_name = db.Column(db.String(100), nullable=False)
    address = db.Column(db.String(200), nullable=False)
    pincode = db.Column(db.String(10), nullable=False)
    capacity = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Float, nullable=False)

    slots = db.relationship('ParkingSlot', back_populates='location', cascade='all, delete-orphan')

class ParkingSlot(db.Model):
    __tablename__ = 'parking_slots'
    id = db.Column(db.Integer, primary_key=True)
    location_id = db.Column(db.Integer, db.ForeignKey('parking_locations.id'), nullable=False)
    slot_number = db.Column(db.String(50), nullable=False)
    is_booked = db.Column(db.Boolean, default=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)

    location = db.relationship('ParkingLocation', back_populates='slots')
    user = db.relationship('User', back_populates='slots')
    bookings = db.relationship('Booking', back_populates='slot', cascade='all, delete-orphan')

class Booking(db.Model):
    __tablename__ = 'bookings'
    id = db.Column(db.Integer, primary_key=True)
    vehicle_number = db.Column(db.String(50), nullable=False, unique=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    slot_id = db.Column(db.Integer, db.ForeignKey('parking_slots.id'), nullable=False)
    booking_date = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    duration = db.Column(db.Integer, nullable=False)  # Duration in hours
    total_cost = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(50), nullable=False, default='Occupied')

    user = db.relationship('User', back_populates='bookings')
    slot = db.relationship('ParkingSlot', back_populates='bookings')

def create_auto_admin():
    if_exists = User.query.filter_by(is_admin=True).first()
    if not if_exists:
        admin = User(
            id=1,
            username='admin',
            password=generate_password_hash('admin123'),
            email='admin@admin.com',
            fullname='Admin',
            address='No Address',
            pincode='000000',
            is_admin=True
        )
        db.session.add(admin)
        db.session.commit()
        print('Admin created successfully.')
    else:
        print('Admin already exists.')

app = create_app()
with app.app_context():
    db.create_all()
    create_auto_admin()

@app.route('/')
def home():
    return render_template('dashboard.html')

@app.route('/login.html', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        return render_template('login.html')
    else:
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        if user:
            if check_password_hash(user.password, password):
                return render_template('dashboard.html', user=user)
            else:
                print('password is incorrect')
                return render_template('login.html', error='Invalid credentials')
        else:
            print('user not found')
            return redirect('/register.html')

@app.route('/register.html', methods=['GET', 'POST'])
def signup():
    if request.method == 'GET':
        return render_template('register.html')
    else:
        username = request.form.get('username')
        password = request.form.get('password')
        email = request.form.get('email')
        fullname = request.form.get('fullname')
        address = request.form.get('address')
        pincode = request.form.get('pincode')

        if User.query.filter_by(username=username).first():
            return render_template('register.html', error='Username already exists')
        
        if User.query.filter_by(email=email).first():
            return render_template('register.html', error='Email already exists')

        new_user = User(
            username=username,
            password=generate_password_hash(password),
            email=email,
            fullname=fullname,
            address=address,
            pincode=pincode
        )
        try:
            db.session.add(new_user)
            db.session.commit()
            return render_template('login.html', success='Registration successful, please login')
        except IntegrityError:
            db.session.rollback()
            return render_template('register.html', error='A user with that username or email already exists')
        

if __name__ == '__main__':
    app.run(debug=True)
