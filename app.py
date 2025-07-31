from flask import Flask, render_template,request, redirect, url_for, session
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
    return render_template('home.html')

@app.route('/login.html', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        return render_template('login.html')
    else:
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            session.clear()
            session['user_id'] = user.id  # save logged in user
            return redirect(url_for('dashboard'))
        else:
            error = 'Invalid credentials' if user else 'User not found'
            return render_template('login.html', error=error)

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
        
@app.route('/logout', methods=['POST'])
def logout():
    session.clear()  # handle logout
    return redirect(url_for('home'))


from flask import g

@app.before_request
def load_logged_in_user():
    user_id = session.get('user_id')
    if user_id is None:
        g.user = None
    else:
        g.user = User.query.get(user_id)

@app.route('/dashboard')
def dashboard():
    if g.user is None:
        return redirect(url_for('login'))
    return render_template('dashboard.html', user=g.user)



from flask import request, redirect, url_for, flash

# Route to display parking locations (list page)
@app.route('/parking')
def manage_parking_locations():
    query = request.args.get('q', '')
    if query:
        search = f"%{query}%"
        locations = ParkingLocation.query.filter(
            db.or_(
                ParkingLocation.primary_location_name.ilike(search),
                ParkingLocation.address.ilike(search),
                ParkingLocation.pincode.ilike(search)
            )
        ).all()
    else:
        locations = ParkingLocation.query.all()
    return render_template('parking.html', locations=locations)


# Route to show Add Location form and handle submission
@app.route('/add_parking_location', methods=['GET', 'POST'])
def add_parking_location():
    if request.method == 'POST':
        name = request.form.get('primary_location_name')
        address = request.form.get('address')
        pincode = request.form.get('pincode')
        capacity = request.form.get('capacity')
        price = request.form.get('price')

        if not (name and address and pincode and capacity and price):
            flash('Please fill out all fields', 'danger')
            return redirect(url_for('add_parking_location'))

        try:
            capacity = int(capacity)
            price = float(price)
        except ValueError:
            flash('Capacity must be integer and price must be numeric', 'danger')
            return redirect(url_for('add_parking_location'))

        new_location = ParkingLocation(
            primary_location_name=name,
            address=address,
            pincode=pincode,
            capacity=capacity,
            price=price
        )
        db.session.add(new_location)
        db.session.commit()

        slot_list = []
        for slot_num in range(1, int(capacity) + 1):
            slot = ParkingSlot(
                location_id=new_location.id,
                slot_number=str(slot_num),  # slot numbers as strings like '1', '2', ...
                is_booked=False,
                user_id=None
            )
            slot_list.append(slot)

        db.session.bulk_save_objects(slot_list)  # Efficient bulk insert
        db.session.commit()

        flash('New parking location added successfully!', 'success')
        return redirect(url_for('manage_parking_locations'))
    else:
        return render_template('add_parking_location.html')


# Route to show Edit Location form and handle update
@app.route('/edit_parking_location/<int:location_id>', methods=['GET', 'POST'])
def edit_parking_location(location_id):
    location = ParkingLocation.query.get_or_404(location_id)

    if request.method == 'POST':
        location.primary_location_name = request.form.get('primary_location_name')
        location.address = request.form.get('address')
        location.pincode = request.form.get('pincode')

        capacity = request.form.get('capacity')
        price = request.form.get('price')

        if not (location.primary_location_name and location.address and location.pincode and capacity and price):
            flash('Please fill out all fields', 'danger')
            return redirect(url_for('edit_parking_location', location_id=location_id))

        try:
            location.capacity = int(capacity)
            location.price = float(price)
        except ValueError:
            flash('Capacity must be integer and price must be numeric', 'danger')
            return redirect(url_for('edit_parking_location', location_id=location_id))

        db.session.commit()
        flash('Parking location updated successfully!', 'success')
        return redirect(url_for('manage_parking_locations'))
    else:
        return render_template('edit_parking_location.html', location=location)


# Route to handle delete location (GET or POST)
@app.route('/delete_parking_location/<int:location_id>', methods=['POST','GET'])
def delete_parking_location(location_id):
    location = ParkingLocation.query.get_or_404(location_id)
    db.session.delete(location)
    db.session.commit()
    flash('Parking location deleted successfully!', 'success')
    return redirect(url_for('manage_parking_locations'))

@app.route('/slot/<int:slot_id>')
def view_parking_slot(slot_id):
    slot = ParkingSlot.query.get_or_404(slot_id)
    return render_template('view_parking_slot.html', slot=slot)

@app.route('/delete_parking_slot/<int:slot_id>', methods=['POST'])
def delete_parking_slot(slot_id):
    slot = ParkingSlot.query.get_or_404(slot_id)
    if slot.is_booked:
        flash("Can't delete: Slot is occupied.", "danger")
        return redirect(url_for('view_parking_slot', slot_id=slot_id))
    db.session.delete(slot)
    db.session.commit()
    flash("Slot deleted successfully.", "success")
    # You might want to redirect back to the lot's page or parking listing
    return redirect(url_for('manage_parking_locations'))


@app.route('/my_bookings')
def my_bookings():
    if g.user is None or g.user.is_admin:
        return redirect(url_for('dashboard'))
    # Fetch most recent bookings (limit to 10 for display)
    recent_bookings = (
        Booking.query
        .filter_by(user_id=g.user.id)
        .order_by(Booking.booking_date.desc())
        .limit(10)
        .all()
    )
    # Fetch location names for each booking
    booking_data = []
    for booking in recent_bookings:
        location_name = booking.slot.location.primary_location_name if booking.slot and booking.slot.location else 'N/A'
        booking_data.append({
            "id": booking.id,
            "location": location_name,
            "vehicle_no": booking.vehicle_number,
            "timestamp": booking.booking_date.strftime("%Y-%m-%d %H:%M"),
            "status": booking.status
        })
    return render_template('my_bookings.html', bookings=booking_data)


@app.route('/book_parking', methods=['GET', 'POST'])
def book_parking():
    if g.user is None or g.user.is_admin:
        return redirect(url_for('dashboard'))

    searchby = request.args.get('searchby', 'location_name')
    query = request.args.get('q', '').strip()
    
    # Build the query
    q_filter = []
    if query:
        like_query = f"%{query}%"
        if searchby == 'location_name':
            q_filter.append(ParkingLocation.primary_location_name.ilike(like_query))
        elif searchby == 'pincode':
            q_filter.append(ParkingLocation.pincode.ilike(like_query))
    locations = ParkingLocation.query
    if q_filter:
        locations = locations.filter(db.or_(*q_filter))
    locations = locations.all()

    # For each location, show how many slots are available
    display_lots = []
    for lot in locations:
        total = lot.capacity
        booked = ParkingSlot.query.filter_by(location_id=lot.id, is_booked=True).count()
        available = total - booked
        display_lots.append({
            "id": lot.id,
            "name": lot.primary_location_name,
            "address": lot.address,
            "pincode": lot.pincode,
            "available": available,
            "price": lot.price
        })

    return render_template('book_parking.html', lots=display_lots, searchby=searchby, query=query)

@app.route('/book_slot/<int:location_id>', methods=['POST'])
def book_slot(location_id):
    if g.user is None or g.user.is_admin:
        return redirect(url_for('dashboard'))
    # Find a free slot
    slot = ParkingSlot.query.filter_by(location_id=location_id, is_booked=False).first()
    if not slot:
        flash("No available slots at this location!", "danger")
        return redirect(url_for('book_parking'))
    # Book it for 1 hour (could add a form for duration)
    vehicle_number = request.form.get('vehicle_number')
    duration = int(request.form.get('duration', 1))
    slot.is_booked = True
    slot.user_id = g.user.id
    booking = Booking(
        vehicle_number=vehicle_number,
        user_id=g.user.id,
        slot_id=slot.id,
        duration=duration,
        total_cost=slot.location.price * duration,
        status='Occupied'
    )
    db.session.add(booking)
    db.session.commit()
    flash("Parking slot booked successfully!", "success")
    return redirect(url_for('my_bookings'))


@app.route('/release_booking/<int:booking_id>', methods=['GET', 'POST'])
def release_booking(booking_id):
    if g.user is None or g.user.is_admin:
        return redirect(url_for('dashboard'))
    booking = Booking.query.filter_by(id=booking_id, user_id=g.user.id).first_or_404()
    slot = ParkingSlot.query.get(booking.slot_id)
    lot = ParkingLocation.query.get(slot.location_id)

    # Only allow if it's currently active
    if booking.status not in ['Occupied', 'Parked']:
        flash('This booking is already released.', 'info')
        return redirect(url_for('my_bookings'))

    if request.method == 'POST':
        releasing_time = datetime.utcnow()
        hours = (releasing_time - booking.booking_date).total_seconds() / 3600.0
        booking.duration = max(1, round(hours))
        booking.total_cost = lot.price * booking.duration
        booking.status = 'Parked Out'
        db.session.commit()
        slot.is_booked = False
        slot.user_id = None
        db.session.commit()
        flash('Parking spot released successfully!', 'success')
        return redirect(url_for('my_bookings'))

    # Fix: pass 'form'
    prefill = {
        "spot_id": slot.id,
        "vehicle_number": booking.vehicle_number if booking else "",
        "parking_time": booking.booking_date.strftime('%Y-%m-%d %H:%M') if booking else "",
        "releasing_time": datetime.utcnow().strftime('%Y-%m-%d %H:%M'),
        "total_cost": "",  # You may want to calculate/suggest cost here
        "location": lot.primary_location_name if lot else "",
    }
    return render_template('release_spot_form.html', form=prefill)



# In your app.py or main file after app creation:
from datetime import datetime
app.jinja_env.globals.update(now=lambda: datetime.utcnow())

from flask import abort

@app.route('/manage_users')
def manage_users():
    # Only allow admin users
    if g.user is None or not g.user.is_admin:
        return redirect(url_for('dashboard'))
    users = User.query.filter(User.id != g.user.id).all()  # Exclude self if you want
    return render_template('manage_users.html', users=users)

@app.route('/edit_user/<int:user_id>', methods=['GET', 'POST'])
def edit_user(user_id):
    if g.user is None or not g.user.is_admin:
        return redirect(url_for('dashboard'))
    user = User.query.get_or_404(user_id)
    if request.method == 'POST':
        # Update user fields from form post
        user.username = request.form.get('username')
        user.fullname = request.form.get('fullname')
        user.address = request.form.get('address')
        user.pincode = request.form.get('pincode')
        # Optional: Update email but with care (handle uniqueness)
        user.email = request.form.get('email')

        try:
            db.session.commit()
            flash('User updated successfully!', 'success')
            return redirect(url_for('manage_users'))
        except IntegrityError:
            db.session.rollback()
            flash('Username or email already exists!', 'danger')
            return redirect(url_for('edit_user', user_id=user_id))
    return render_template('edit_user.html', user=user)

@app.route('/delete_user/<int:user_id>', methods=['POST'])
def delete_user(user_id):
    if g.user is None or not g.user.is_admin:
        return redirect(url_for('dashboard'))
    user = User.query.get_or_404(user_id)
    if user.is_admin:
        flash('Cannot delete admin user!', 'danger')
        return redirect(url_for('manage_users'))
    db.session.delete(user)
    db.session.commit()
    flash('User deleted successfully!', 'success')
    return redirect(url_for('manage_users'))

import io
import base64
import matplotlib.pyplot as plt
from flask import send_file

@app.route('/admin/summary')
def admin_summary():
    if g.user is None or not g.user.is_admin:
        return redirect(url_for('dashboard'))

    # Query parking locations and slots
    locations = ParkingLocation.query.all()

    # Aggregate total capacity and occupancy
    total_capacity = sum(loc.capacity for loc in locations)
    total_occupied = sum(
        ParkingSlot.query.filter_by(location_id=loc.id, is_booked=True).count()
        for loc in locations
    )

    # Aggregate revenue from bookings
    total_revenue = db.session.query(db.func.sum(Booking.total_cost)).scalar() or 0

    # Generate bar chart - Available vs Occupied
    fig1, ax1 = plt.subplots(figsize=(5,3))
    ax1.bar(['Available', 'Occupied'], [total_capacity - total_occupied, total_occupied], color=['#25df97', '#fc6b83'])
    ax1.set_title('Available vs Occupied Spots')
    ax1.set_ylabel('Number of Spots')

    buf1 = io.BytesIO()
    plt.savefig(buf1, format='png', bbox_inches='tight')
    buf1.seek(0)
    bar_chart_data = base64.b64encode(buf1.getvalue()).decode()
    plt.close(fig1)

    # Generate pie chart - revenue distribution by location
    labels = []
    sizes = []
    for loc in locations:
        revenue = sum(b.total_cost for slot in loc.slots for b in slot.bookings)
        if revenue > 0:
            labels.append(loc.primary_location_name)
            sizes.append(revenue)

    fig2, ax2 = plt.subplots(figsize=(5,3))
    if sizes:
        ax2.pie(sizes, labels=labels, autopct='%1.1f%%', startangle=90, colors=plt.cm.Paired.colors)
        ax2.axis('equal')
        ax2.set_title('Revenue Distribution')
    else:
        ax2.text(0.5, 0.5, "No revenue data", ha='center', va='center')
        ax2.axis('off')

    buf2 = io.BytesIO()
    plt.savefig(buf2, format='png', bbox_inches='tight')
    buf2.seek(0)
    pie_chart_data = base64.b64encode(buf2.getvalue()).decode()
    plt.close(fig2)

    bar_chart_url = "data:image/png;base64," + bar_chart_data
    pie_chart_url = "data:image/png;base64," + pie_chart_data

    return render_template('admin_summary.html',
                           bar_chart_url=bar_chart_url,
                           pie_chart_url=pie_chart_url,
                           total_capacity=total_capacity,
                           total_occupied=total_occupied,
                           total_revenue=total_revenue)

@app.route('/user_summary')
def user_summary():
    if g.user is None:
        return redirect(url_for('login'))

    # Fetch all bookings by the logged-in user
    user_bookings = Booking.query.filter_by(user_id=g.user.id).order_by(Booking.booking_date.desc()).all()

    total_bookings = len(user_bookings)
    active_bookings = sum(1 for b in user_bookings if b.status.lower() in ['occupied', 'parked'])
    total_hours = sum(b.duration for b in user_bookings)
    total_cost = sum(b.total_cost for b in user_bookings)

    # Prepare recent bookings data (limit 10)
    recent_bookings = []
    for b in user_bookings[:10]:
        slot = getattr(b, 'slot', None)
        location = getattr(slot, 'location', None) if slot else None
        location_name = getattr(location, 'primary_location_name', 'N/A') if location else 'N/A'
        recent_bookings.append({
            'id': b.id,
            'location_name': location_name,
            'vehicle_number': b.vehicle_number,
            'booking_date': b.booking_date,
            'duration': b.duration,
            'total_cost': b.total_cost,
            'status': b.status
        })


    return render_template('user_summary.html',
                           total_bookings=total_bookings,
                           active_bookings=active_bookings,
                           total_hours=total_hours,
                           total_cost=total_cost,
                           recent_bookings=recent_bookings)


if __name__ == '__main__':
    app.run(debug=True)
