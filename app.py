from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from database import get_db
import os
from datetime import date, timedelta

app = Flask(__name__)

app.config["UPLOAD_FOLDER"] = "static/uploads"
app.secret_key = "plant_tracker_secret_key"


@app.route("/")
def home():
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":
        username = request.form.get("username")
        email = request.form.get("email")
        password = request.form.get("password")
        password2 = request.form.get("password2")

        if not username or not email or not password or not password2:
            flash("All fields are required.")
            return redirect(url_for("register"))

        if password != password2:
            flash("Passwords do not match.")
            return redirect(url_for("register"))

        conn = get_db()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            "SELECT * FROM Users WHERE username = %s OR email = %s",
            (username, email)
        )

        existing_user = cursor.fetchone()

        if existing_user:
            flash("Username or email already exists.")
            cursor.close()
            conn.close()
            return redirect(url_for("register"))

        password_hash = generate_password_hash(password)

        cursor.execute(
            """
            INSERT INTO Users 
            (username, email, password_hash, role, status)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (username, email, password_hash, "gardener", "active")
        )

        conn.commit()

        cursor.close()
        conn.close()

        flash("Registration successful. Please login.")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        if not username or not password:
            flash("Username and password are required.")
            return redirect(url_for("login"))

        conn = get_db()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            "SELECT * FROM Users WHERE username = %s",
            (username,)
        )

        user = cursor.fetchone()

        cursor.close()
        conn.close()

        if not user:
            flash("Wrong username or password.")
            return redirect(url_for("login"))

        if user["status"] != "active":
            flash("This account is disabled.")
            return redirect(url_for("login"))

        if not check_password_hash(user["password_hash"], password):
            flash("Wrong username or password.")
            return redirect(url_for("login"))

        session["user_id"] = user["id"]
        session["username"] = user["username"]
        session["role"] = user["role"]

        flash("Login successful.")

        if user["role"] == "admin":
            return redirect(url_for("admin_dashboard"))

        return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        flash("Please login first.")
        return redirect(url_for("login"))

    return render_template("dashboard.html")


@app.route("/admin/dashboard")
def admin_dashboard():

    if "user_id" not in session:
        flash("Please login first.")
        return redirect(url_for("login"))

    if session.get("role") != "admin":
        flash("You are not allowed to access this page.")
        return redirect(url_for("dashboard"))

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT COUNT(*) AS total_users FROM Users")
    total_users = cursor.fetchone()["total_users"]

    cursor.execute("SELECT COUNT(*) AS total_plants FROM Plants")
    total_plants = cursor.fetchone()["total_plants"]

    cursor.close()
    conn.close()

    return render_template(
        "admin_dashboard.html",
        total_users=total_users,
        total_plants=total_plants
    )


@app.route("/logout")
def logout():
    session.clear()
    flash("You have logged out.")
    return redirect(url_for("login"))
    
@app.route("/plant/add", methods=["GET", "POST"])
def add_plant():

    if "user_id" not in session:
        flash("Please login first.")
        return redirect(url_for("login"))

    if request.method == "POST":

        name = request.form.get("name")
        species = request.form.get("species")
        plant_type = request.form.get("type")
        water_frequency = request.form.get("water_frequency")
        sunlight = request.form.get("sunlight")
        difficulty = request.form.get("difficulty")
        is_public = request.form.get("is_public")

        if not name:
            flash("Plant name is required.")
            return redirect(url_for("add_plant"))

        if not water_frequency:
            flash("Water frequency is required.")
            return redirect(url_for("add_plant"))

        photo_path = None

        photo = request.files.get("photo")

        if photo and photo.filename != "":
            filename = secure_filename(photo.filename)
            save_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
            photo.save(save_path)
            photo_path = "uploads/" + filename

        if is_public == "on":
            is_public_value = 1
        else:
            is_public_value = 0

        next_watering = date.today() + timedelta(days=int(water_frequency))

        conn = get_db()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO Plants
            (user_id, name, species, type, water_frequency, sunlight, difficulty,
             photo_path, is_public, health_status, next_watering)
            VALUES
            (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                session["user_id"],
                name,
                species,
                plant_type,
                water_frequency,
                sunlight,
                difficulty,
                photo_path,
                is_public_value,
                "Good",
                next_watering
            )
        )

        conn.commit()

        cursor.close()
        conn.close()

        flash("Plant added successfully.")
        return redirect(url_for("my_plants"))

    return render_template("add_plant.html")

@app.route("/my-plants")
def my_plants():

    if "user_id" not in session:
        flash("Please login first.")
        return redirect(url_for("login"))

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT *
        FROM Plants
        WHERE user_id = %s
        ORDER BY id DESC
        """,
        (session["user_id"],)
    )

    plants = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template("my_plants.html", plants=plants)
    
@app.route("/api/plant/water", methods=["POST"])
def water_plant():

    if "user_id" not in session:
        return jsonify({
            "success": False,
            "message": "Please login first."
        })

    plant_id = request.form.get("plant_id")

    if not plant_id:
        return jsonify({
            "success": False,
            "message": "Missing plant id."
        })

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT *
        FROM Plants
        WHERE id = %s AND user_id = %s
        """,
        (plant_id, session["user_id"])
    )

    plant = cursor.fetchone()

    if not plant:
        cursor.close()
        conn.close()

        return jsonify({
            "success": False,
            "message": "Plant not found or unauthorized."
        })

    water_frequency = plant["water_frequency"]

    new_next_watering = date.today() + timedelta(days=int(water_frequency))

    cursor.execute(
        """
        INSERT INTO Care_Activity
        (plant_id, type, notes)
        VALUES
        (%s, %s, %s)
        """,
        (plant_id, "Watered", None)
    )

    cursor.execute(
        """
        UPDATE Plants
        SET next_watering = %s
        WHERE id = %s AND user_id = %s
        """,
        (new_next_watering, plant_id, session["user_id"])
    )

    conn.commit()

    cursor.close()
    conn.close()

    return jsonify({
        "success": True,
        "message": "Watered successfully.",
        "next_watering": str(new_next_watering)
    })

@app.route("/gallery")
def gallery():
    return render_template("gallery.html")


@app.route("/api/public-plants")
def api_public_plants():

    search = request.args.get("search", "")
    plant_type = request.args.get("type", "")
    sunlight = request.args.get("sunlight", "")
    difficulty = request.args.get("difficulty", "")

    query = """
        SELECT id, name, species, type, water_frequency, sunlight, difficulty,
               photo_path, health_status, next_watering
        FROM Plants
        WHERE is_public = 1
    """

    params = []

    if search:
        query += " AND (name LIKE %s OR species LIKE %s)"
        params.append("%" + search + "%")
        params.append("%" + search + "%")

    if plant_type:
        query += " AND type = %s"
        params.append(plant_type)

    if sunlight:
        query += " AND sunlight = %s"
        params.append(sunlight)

    if difficulty:
        query += " AND difficulty = %s"
        params.append(difficulty)

    query += " ORDER BY id DESC"

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(query, tuple(params))
    plants = cursor.fetchall()

    cursor.close()
    conn.close()

    return jsonify(plants)

@app.route("/admin/users")
def admin_users():

    if "user_id" not in session:
        flash("Please login first.")
        return redirect(url_for("login"))

    if session.get("role") != "admin":
        flash("You are not allowed to access this page.")
        return redirect(url_for("dashboard"))

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT id, username, email, join_date, role, status
        FROM Users
        ORDER BY id DESC
        """
    )

    users = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template("admin_users.html", users=users)

@app.route("/api/admin/user/action", methods=["POST"])
def admin_user_action():

    if "user_id" not in session:
        return jsonify({
            "success": False,
            "message": "Please login first."
        })

    if session.get("role") != "admin":
        return jsonify({
            "success": False,
            "message": "Unauthorized."
        })

    user_id = request.form.get("user_id")
    action = request.form.get("action")

    if not user_id or not action:
        return jsonify({
            "success": False,
            "message": "Missing data."
        })

    if int(user_id) == int(session["user_id"]):
        return jsonify({
            "success": False,
            "message": "You cannot change your own account."
        })

    conn = get_db()
    cursor = conn.cursor()

    if action == "disable":
        cursor.execute(
            "UPDATE Users SET status = 'disabled' WHERE id = %s",
            (user_id,)
        )

    elif action == "enable":
        cursor.execute(
            "UPDATE Users SET status = 'active' WHERE id = %s",
            (user_id,)
        )

    elif action == "delete":
        cursor.execute(
            "DELETE FROM Users WHERE id = %s",
            (user_id,)
        )

    else:
        cursor.close()
        conn.close()

        return jsonify({
            "success": False,
            "message": "Invalid action."
        })

    conn.commit()

    cursor.close()
    conn.close()

    return jsonify({
        "success": True,
        "message": "Action completed."
    })

@app.route("/plant/<int:plant_id>")
def plant_detail(plant_id):

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT *
        FROM Plants
        WHERE id = %s
        """,
        (plant_id,)
    )

    plant = cursor.fetchone()

    if not plant:
        cursor.close()
        conn.close()
        return render_template("404.html"), 404

    is_owner = False

    if "user_id" in session and int(plant["user_id"]) == int(session["user_id"]):
        is_owner = True

    if not is_owner and int(plant["is_public"]) != 1:
        cursor.close()
        conn.close()
        flash("You are not allowed to view this plant.")
        return redirect(url_for("gallery"))

    cursor.execute(
        """
        SELECT *
        FROM Care_Activity
        WHERE plant_id = %s
        ORDER BY activity_date DESC, id DESC
        """,
        (plant_id,)
    )

    activities = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "plant_detail.html",
        plant=plant,
        activities=activities,
        is_owner=is_owner
    )

@app.route("/plant/<int:plant_id>/activity", methods=["POST"])
def add_care_activity(plant_id):

    if "user_id" not in session:
        flash("Please login first.")
        return redirect(url_for("login"))

    activity_type = request.form.get("activity_type")
    notes = request.form.get("notes")
    activity_date = request.form.get("activity_date")

    if not activity_type:
        flash("Activity type is required.")
        return redirect(url_for("plant_detail", plant_id=plant_id))

    if not activity_date:
        activity_date = date.today()

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT *
        FROM Plants
        WHERE id = %s AND user_id = %s
        """,
        (plant_id, session["user_id"])
    )

    plant = cursor.fetchone()

    if not plant:
        cursor.close()
        conn.close()
        flash("Plant not found or unauthorized.")
        return redirect(url_for("my_plants"))

    cursor.execute(
        """
        INSERT INTO Care_Activity
        (plant_id, type, notes, activity_date)
        VALUES
        (%s, %s, %s, %s)
        """,
        (plant_id, activity_type, notes, activity_date)
    )

    conn.commit()

    cursor.close()
    conn.close()

    flash("Care activity added.")
    return redirect(url_for("plant_detail", plant_id=plant_id))

@app.route("/plant/<int:plant_id>/health", methods=["POST"])
def update_health_status(plant_id):

    if "user_id" not in session:
        flash("Please login first.")
        return redirect(url_for("login"))

    health_status = request.form.get("health_status")

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT *
        FROM Plants
        WHERE id = %s AND user_id = %s
        """,
        (plant_id, session["user_id"])
    )

    plant = cursor.fetchone()

    if not plant:
        cursor.close()
        conn.close()
        flash("Plant not found or unauthorized.")
        return redirect(url_for("my_plants"))

    cursor.execute(
        """
        UPDATE Plants
        SET health_status = %s
        WHERE id = %s AND user_id = %s
        """,
        (health_status, plant_id, session["user_id"])
    )

    conn.commit()

    cursor.close()
    conn.close()

    flash("Health status updated.")
    return redirect(url_for("plant_detail", plant_id=plant_id))

@app.route("/plant/edit/<int:plant_id>", methods=["GET", "POST"])
def edit_plant(plant_id):

    if "user_id" not in session:
        flash("Please login first.")
        return redirect(url_for("login"))

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT *
        FROM Plants
        WHERE id = %s AND user_id = %s
        """,
        (plant_id, session["user_id"])
    )

    plant = cursor.fetchone()

    if not plant:
        cursor.close()
        conn.close()
        flash("Plant not found or unauthorized.")
        return redirect(url_for("my_plants"))

    if request.method == "POST":

        name = request.form.get("name")
        species = request.form.get("species")
        plant_type = request.form.get("type")
        water_frequency = request.form.get("water_frequency")
        sunlight = request.form.get("sunlight")
        difficulty = request.form.get("difficulty")
        is_public = request.form.get("is_public")

        if is_public == "on":
            is_public_value = 1
        else:
            is_public_value = 0

        photo_path = plant["photo_path"]

        photo = request.files.get("photo")

        if photo and photo.filename != "":
            filename = secure_filename(photo.filename)
            save_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
            photo.save(save_path)
            photo_path = "uploads/" + filename

        cursor.execute(
            """
            UPDATE Plants
            SET name = %s,
                species = %s,
                type = %s,
                water_frequency = %s,
                sunlight = %s,
                difficulty = %s,
                photo_path = %s,
                is_public = %s
            WHERE id = %s AND user_id = %s
            """,
            (
                name,
                species,
                plant_type,
                water_frequency,
                sunlight,
                difficulty,
                photo_path,
                is_public_value,
                plant_id,
                session["user_id"]
            )
        )

        conn.commit()

        cursor.close()
        conn.close()

        flash("Plant updated successfully.")
        return redirect(url_for("plant_detail", plant_id=plant_id))

    cursor.close()
    conn.close()

    return render_template("edit_plant.html", plant=plant)

@app.errorhandler(404)
def page_not_found(error):
    return render_template("404.html"), 404




if __name__ == "__main__":
    app.run(debug=True)