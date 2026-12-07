"""Run with:  python test_exercises.py   (uses an in-memory database)."""
import base64, os
os.environ['DATABASE_URL'] = 'sqlite:///:memory:'

from werkzeug.security import generate_password_hash
from app import app, db
from models import User, Student
import io

app.config['WTF_CSRF_ENABLED'] = False
PNG = base64.b64decode(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==')


def check(label, cond):
    print(f"[{'PASS' if cond else 'FAIL'}] {label}")


def login(client, email, pw):
    return client.post('/login', data={'email': email, 'password': pw}, follow_redirects=True)


with app.app_context():
    db.create_all()
    db.session.add(User(email='admin@tup.edu.ph', password=generate_password_hash('admin123'), role='admin'))
    db.session.add(User(email='viewer@tup.edu.ph', password=generate_password_hash('viewer123'), role='viewer'))
    db.session.commit()

print("=== Exercise 1: Role-Based Student Management ===")
viewer = app.test_client()
r = login(viewer, 'viewer@tup.edu.ph', 'viewer123')
check("Viewer login shows role in flash message", b'Logged in successfully as viewer' in r.data)
r = viewer.get('/students')
check("Viewer sees read-only list (no Add Student button)", b'Add Student' not in r.data)
r = viewer.post('/add-student', data={'name': 'Hacker', 'email': 'h@x.com'}, follow_redirects=True)
check("Viewer add attempt blocked with permission warning", b'Permission denied' in r.data)
with app.app_context():
    check("No student was created by viewer", Student.query.count() == 0)

admin = app.test_client()
login(admin, 'admin@tup.edu.ph', 'admin123')
r = admin.get('/students')
check("Admin sees Add Student form", b'Add Student' in r.data)
r = admin.post('/add-student', data={'name': 'Maria Santos', 'email': 'maria@example.com'}, follow_redirects=True)
check("Admin can add a student", b'Maria Santos' in r.data)
r = admin.post('/add-student', data={'name': 'Maria Again', 'email': 'maria@example.com'}, follow_redirects=True)
check("Duplicate student email rejected gracefully", b'already exists' in r.data)
with app.app_context():
    sid = Student.query.first().id
r = viewer.post(f'/delete-student/{sid}', follow_redirects=True)
check("Viewer cannot delete", b'Permission denied' in r.data)
r = admin.post(f'/delete-student/{sid}', follow_redirects=True)
check("Admin can delete", b'Student deleted' in r.data)
r = app.test_client().get('/students')
check("Anonymous user redirected to login", r.status_code == 302 and '/login' in r.headers['Location'])

print("\n=== Exercise 2: Profile Management with Image Upload ===")
r = viewer.post('/profile', data={'display_name': 'Juan Dela Cruz',
                                  'picture': (io.BytesIO(PNG), 'me.png', 'image/png')},
                content_type='multipart/form-data', follow_redirects=True)
check("Valid PNG upload accepted, success flash shown", b'Profile updated successfully' in r.data)
check("Dashboard shows updated display name", b'Juan Dela Cruz' in r.data)
with app.app_context():
    u = User.query.filter_by(email='viewer@tup.edu.ph').first()
    fn = u.image_filename
    check("Filename stored in DB and secured (user_<id>_me.png)", fn == f'user_{u.id}_me.png')
    check("File saved in static/uploads", os.path.exists(os.path.join(app.static_folder, 'uploads', fn)))
check("<img> rendered with /static/uploads/ path", f'static/uploads/{fn}'.encode() in r.data)
r = viewer.post('/profile', data={'display_name': 'Juan',
                                  'picture': (io.BytesIO(b'not an image'), 'evil.txt', 'text/plain')},
                content_type='multipart/form-data', follow_redirects=True)
check("Non-image (.txt) rejected", b'Images only' in r.data or b'Invalid file' in r.data)
r = viewer.post('/profile', data={'display_name': 'Juan',
                                  'picture': (io.BytesIO(b'<?php ?>'), 'shell.png', 'text/plain')},
                content_type='multipart/form-data', follow_redirects=True)
check("Fake .png with wrong MIME type rejected", b'Invalid file' in r.data)
with app.app_context():
    check("Admin profile unaffected by viewer's update",
          User.query.filter_by(email='admin@tup.edu.ph').first().display_name is None)

# cleanup uploaded test file
os.remove(os.path.join(app.static_folder, 'uploads', fn))
