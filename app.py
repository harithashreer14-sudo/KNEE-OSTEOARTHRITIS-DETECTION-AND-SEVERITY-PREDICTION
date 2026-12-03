from flask import Flask, render_template, request, redirect, url_for, session
import mysql.connector
import joblib
import numpy as np


# =========================================================
# FLASK APPLICATION
# =========================================================

app = Flask(__name__)

app.secret_key = "knee_osteoarthritis_secret_key"


# =========================================================
# MYSQL DATABASE CONNECTION
# =========================================================

def get_db_connection():

    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="hari",
        database="knee_osteoarthritis"
    )


# =========================================================
# LOAD MACHINE LEARNING MODEL
# =========================================================

model = joblib.load("osteoarthritis_model.pkl")


# =========================================================
# HOME PAGE
# =========================================================

@app.route("/")
def home():

    return render_template("index.html")


# =========================================================
# PATIENT REGISTRATION
# =========================================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "").strip()

        # Check empty fields
        if not name or not email or not password:

            return """
            <h2>Please fill all the fields.</h2>
            <a href="/register">Back to Register</a>
            """

        connection = None
        cursor = None

        try:

            connection = get_db_connection()

            cursor = connection.cursor()

            # Check whether email already exists
            cursor.execute(
                """
                SELECT id
                FROM users
                WHERE email = %s
                """,
                (email,)
            )

            existing_user = cursor.fetchone()

            if existing_user:

                return """
                <h2>Email Already Registered</h2>

                <p>
                This email is already registered.
                Please login using your existing account.
                </p>

                <a href="/login">
                Go to Login
                </a>
                """

            # Create patient account
            cursor.execute(
                """
                INSERT INTO users
                (
                    name,
                    email,
                    password
                )
                VALUES
                (
                    %s,
                    %s,
                    %s
                )
                """,
                (
                    name,
                    email,
                    password
                )
            )

            connection.commit()

            # After registration go to login
            return redirect(
                url_for("login")
            )

        except mysql.connector.Error as error:

            return f"""
            <h2>Database Error</h2>

            <p>{error}</p>

            <a href="/register">
            Back to Register
            </a>
            """

        finally:

            if cursor:
                cursor.close()

            if connection:
                connection.close()

    return render_template(
        "register.html"
    )


# =========================================================
# COMMON LOGIN
#
# SAME LOGIN PAGE FOR:
# 1. PATIENT
# 2. DOCTOR
#
# NO ROLE DROPDOWN REQUIRED
#
# FIRST CHECK USERS TABLE
# THEN CHECK DOCTORS TABLE
# =========================================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get(
            "email",
            ""
        ).strip()

        password = request.form.get(
            "password",
            ""
        ).strip()


        # =====================================================
        # CHECK ONLY EMAIL AND PASSWORD
        # =====================================================

        if not email or not password:

            return """
            <h2>Please fill all the fields.</h2>

            <a href="/login">
            Back to Login
            </a>
            """


        connection = None
        cursor = None


        try:

            connection = get_db_connection()

            cursor = connection.cursor(
                dictionary=True
            )


            # =================================================
            # STEP 1
            # CHECK PATIENT ACCOUNT
            # =================================================

            cursor.execute(
                """
                SELECT
                    id,
                    name,
                    email,
                    password
                FROM users
                WHERE email = %s
                """,
                (email,)
            )


            user = cursor.fetchone()


            # =================================================
            # PATIENT FOUND
            # =================================================

            if user is not None:

                # Check patient password

                if str(user["password"]) != password:

                    return """
                    <h2>Incorrect Password</h2>

                    <p>
                    Please check your password and try again.
                    </p>

                    <a href="/login">
                    Back to Login
                    </a>
                    """


                # Clear previous session

                session.clear()


                # Store patient session

                session["user_id"] = user["id"]

                session["user_name"] = user["name"]

                session["user_email"] = user["email"]

                session["role"] = "patient"


                # Patient goes to prediction page

                return redirect(
                    url_for("prediction")
                )


            # =================================================
            # STEP 2
            # PATIENT NOT FOUND
            # CHECK DOCTOR ACCOUNT
            # =================================================

            cursor.execute(
                """
                SELECT
                    id,
                    name,
                    email,
                    password
                FROM doctors
                WHERE email = %s
                """,
                (email,)
            )


            doctor = cursor.fetchone()


            # =================================================
            # DOCTOR FOUND
            # =================================================

            if doctor is not None:

                # Check doctor password

                if str(doctor["password"]) != password:

                    return """
                    <h2>Incorrect Password</h2>

                    <p>
                    Please check your password and try again.
                    </p>

                    <a href="/login">
                    Back to Login
                    </a>
                    """


                # Clear previous session

                session.clear()


                # Store doctor session

                session["doctor_id"] = doctor["id"]

                session["doctor_name"] = doctor["name"]

                session["doctor_email"] = doctor["email"]

                session["role"] = "doctor"


                # Doctor goes to dashboard

                return redirect(
                    url_for("doctor_dashboard")
                )


            # =================================================
            # NO PATIENT OR DOCTOR ACCOUNT FOUND
            # =================================================

            return """
            <h2>Account Not Found</h2>

            <p>
            No account was found with this email address.
            </p>

            <a href="/register">
            Create Patient Account
            </a>

            <br><br>

            <a href="/login">
            Back to Login
            </a>
            """


        except mysql.connector.Error as error:

            return f"""
            <h2>Database Error</h2>

            <p>{error}</p>

            <a href="/login">
            Back to Login
            </a>
            """


        finally:

            if cursor:

                cursor.close()

            if connection:

                connection.close()


    # =====================================================
    # SHOW LOGIN PAGE
    # =====================================================

    return render_template(
        "login.html"
    )


# =========================================================
# LOGOUT
# =========================================================

@app.route("/logout")
def logout():

    session.clear()

    return redirect(
        url_for("home")
    )


# =========================================================
# PATIENT PREDICTION PAGE
# =========================================================

@app.route("/prediction")
def prediction():

    # Only patient can access prediction

    if session.get("role") != "patient":

        return redirect(
            url_for("login")
        )


    return render_template(
        "prediction.html"
    )


# =========================================================
# MAKE PREDICTION
# =========================================================

@app.route("/predict", methods=["POST"])
def predict():

    # Only patient can make prediction

    if session.get("role") != "patient":

        return redirect(
            url_for("login")
        )


    # =====================================================
    # GET FORM DATA
    # =====================================================

    try:

        age = int(
            request.form["age"]
        )

        gender = int(
            request.form["gender"]
        )

        bmi = float(
            request.form["bmi"]
        )

        knee_pain = int(
            request.form["knee_pain"]
        )

        stiffness = int(
            request.form["stiffness"]
        )

        swelling = int(
            request.form["swelling"]
        )

        walking_difficulty = int(
            request.form["walking_difficulty"]
        )

        stairs_difficulty = int(
            request.form["stairs_difficulty"]
        )

        previous_injury = int(
            request.form["previous_injury"]
        )

        physical_activity = int(
            request.form["physical_activity"]
        )

        family_history = int(
            request.form["family_history"]
        )


    except (ValueError, KeyError):

        return """
        <h2>Invalid Input</h2>

        <p>
        Please enter valid patient details.
        </p>

        <a href="/prediction">
        Back to Prediction
        </a>
        """


    # =====================================================
    # PREPARE ML INPUT
    # =====================================================

    input_data = np.array(
        [[
            age,
            gender,
            bmi,
            knee_pain,
            stiffness,
            swelling,
            walking_difficulty,
            stairs_difficulty,
            previous_injury,
            physical_activity,
            family_history
        ]]
    )


    # =====================================================
    # ML PREDICTION
    # =====================================================

    prediction_value = model.predict(
        input_data
    )[0]


    # =====================================================
    # CONVERT PREDICTION TO TEXT
    # =====================================================

    if prediction_value == 0:

        prediction_text = (
            "Low Risk of Knee Osteoarthritis"
        )

        message = (
            "The patient may have a lower risk "
            "of developing knee osteoarthritis."
        )


    elif prediction_value == 1:

        prediction_text = (
            "Moderate Risk of Knee Osteoarthritis"
        )

        message = (
            "The patient may have a moderate risk "
            "of developing knee osteoarthritis."
        )


    else:

        prediction_text = (
            "High Risk of Knee Osteoarthritis"
        )

        message = (
            "The patient may have a higher risk "
            "of developing knee osteoarthritis."
        )


    # =====================================================
    # SAVE PREDICTION IN DATABASE
    # =====================================================

    connection = None
    cursor = None


    try:

        connection = get_db_connection()

        cursor = connection.cursor()


        cursor.execute(
            """
            INSERT INTO prediction_history
            (
                user_id,
                age,
                gender,
                bmi,
                knee_pain,
                stiffness,
                swelling,
                walking_difficulty,
                stairs_difficulty,
                previous_injury,
                physical_activity,
                family_history,
                prediction
            )
            VALUES
            (
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s
            )
            """,
            (
                session["user_id"],

                age,

                "Male"
                if gender == 1
                else "Female",

                bmi,

                knee_pain,

                stiffness,

                swelling,

                walking_difficulty,

                stairs_difficulty,

                "Yes"
                if previous_injury == 1
                else "No",

                physical_activity,

                "Yes"
                if family_history == 1
                else "No",

                prediction_text
            )
        )


        connection.commit()


        # Get newly created prediction ID

        prediction_id = cursor.lastrowid


        # Show result page

        return render_template(
            "result.html",
            prediction=prediction_text,
            message=message,
            prediction_id=prediction_id
        )


    except mysql.connector.Error as error:

        return f"""
        <h2>Database Error</h2>

        <p>{error}</p>

        <a href="/prediction">
        Back to Prediction
        </a>
        """


    finally:

        if cursor:

            cursor.close()

        if connection:

            connection.close()


# =========================================================
# PATIENT HISTORY
#
# IMPORTANT:
# Shows ONLY logged-in patient's predictions
# =========================================================

@app.route("/history")
def history():

    if session.get("role") != "patient":

        return redirect(
            url_for("login")
        )


    connection = None
    cursor = None


    try:

        connection = get_db_connection()

        cursor = connection.cursor(
            dictionary=True
        )


        # =====================================================
        # IMPORTANT:
        # p.user_id = CURRENT LOGGED-IN USER
        #
        # This prevents other users' history from appearing.
        # =====================================================

        cursor.execute(
            """
            SELECT

                p.id,
                p.user_id,
                p.age,
                p.gender,
                p.bmi,
                p.knee_pain,
                p.stiffness,
                p.swelling,
                p.walking_difficulty,
                p.stairs_difficulty,
                p.previous_injury,
                p.physical_activity,
                p.family_history,
                p.prediction,
                p.created_at,

                c.id AS consultation_id,
                c.status AS consultation_status,
                c.patient_message,
                c.doctor_advice,
                c.prescription,
                c.consultation_date,

                d.name AS doctor_name

            FROM prediction_history p

            LEFT JOIN consultations c
            ON p.id = c.prediction_id

            LEFT JOIN doctors d
            ON c.doctor_id = d.id

            WHERE p.user_id = %s

            ORDER BY p.created_at DESC
            """,
            (
                session["user_id"],
            )
        )


        records = cursor.fetchall()


        return render_template(
            "history.html",
            records=records
        )


    except mysql.connector.Error as error:

        return f"""
        <h2>Database Error</h2>

        <p>{error}</p>

        <a href="/prediction">
        Back to Prediction
        </a>
        """


    finally:

        if cursor:

            cursor.close()

        if connection:

            connection.close()


# =========================================================
# CONSULTATION FORM
# =========================================================

@app.route(
    "/consultation/<int:prediction_id>"
)
def consultation(prediction_id):

    if session.get("role") != "patient":

        return redirect(
            url_for("login")
        )


    connection = None
    cursor = None


    try:

        connection = get_db_connection()

        cursor = connection.cursor(
            dictionary=True
        )


        # Check prediction belongs to logged-in patient

        cursor.execute(
            """
            SELECT *

            FROM prediction_history

            WHERE id = %s

            AND user_id = %s
            """,
            (
                prediction_id,
                session["user_id"]
            )
        )


        prediction_record = cursor.fetchone()


        if prediction_record is None:

            return "Prediction not found."


        return render_template(
            "consultation.html",
            prediction=prediction_record
        )


    except mysql.connector.Error as error:

        return f"""
        <h2>Database Error</h2>

        <p>{error}</p>
        """


    finally:

        if cursor:

            cursor.close()

        if connection:

            connection.close()


# =========================================================
# SUBMIT CONSULTATION
# =========================================================

@app.route(
    "/submit_consultation/<int:prediction_id>",
    methods=["POST"]
)
def submit_consultation(prediction_id):

    if session.get("role") != "patient":

        return redirect(
            url_for("login")
        )


    message = request.form.get(
        "patient_message",
        ""
    ).strip()


    if not message:

        return """
        <h2>Please enter your message.</h2>

        <a href="javascript:history.back()">
        Go Back
        </a>
        """


    connection = None
    cursor = None


    try:

        connection = get_db_connection()

        cursor = connection.cursor()


        # Check prediction belongs to current patient

        cursor.execute(
            """
            SELECT id

            FROM prediction_history

            WHERE id = %s

            AND user_id = %s
            """,
            (
                prediction_id,
                session["user_id"]
            )
        )


        prediction_record = cursor.fetchone()


        if prediction_record is None:

            return "Invalid prediction."


        # Create consultation request

        cursor.execute(
            """
            INSERT INTO consultations
            (
                user_id,
                prediction_id,
                status,
                patient_message
            )
            VALUES
            (
                %s,
                %s,
                %s,
                %s
            )
            """,
            (
                session["user_id"],
                prediction_id,
                "Pending",
                message
            )
        )


        connection.commit()


        return redirect(
            url_for(
                "consultation_success"
            )
        )


    except mysql.connector.Error as error:

        return f"""
        <h2>Database Error</h2>

        <p>{error}</p>
        """


    finally:

        if cursor:

            cursor.close()

        if connection:

            connection.close()


# =========================================================
# CONSULTATION SUCCESS
# =========================================================

@app.route(
    "/consultation_success"
)
def consultation_success():

    if session.get("role") != "patient":

        return redirect(
            url_for("login")
        )


    return render_template(
        "consultation_success.html"
    )


# =========================================================
# DOCTOR DASHBOARD
# =========================================================

@app.route(
    "/doctor_dashboard"
)
def doctor_dashboard():

    if session.get("role") != "doctor":

        return redirect(
            url_for("login")
        )


    connection = None
    cursor = None


    try:

        connection = get_db_connection()

        cursor = connection.cursor(
            dictionary=True
        )


        cursor.execute(
            """
            SELECT

                c.id AS consultation_id,

                c.status,

                c.patient_message,

                c.doctor_advice,

                c.prescription,

                c.consultation_date,

                u.name AS patient_name,

                u.email AS patient_email,

                p.id AS prediction_id,

                p.age,

                p.gender,

                p.bmi,

                p.knee_pain,

                p.stiffness,

                p.swelling,

                p.walking_difficulty,

                p.stairs_difficulty,

                p.previous_injury,

                p.physical_activity,

                p.family_history,

                p.prediction

            FROM consultations c

            JOIN users u
            ON c.user_id = u.id

            JOIN prediction_history p
            ON c.prediction_id = p.id

            WHERE c.doctor_id IS NULL

            OR c.doctor_id = %s

            ORDER BY c.id DESC
            """,
            (
                session["doctor_id"],
            )
        )


        consultations = cursor.fetchall()


        return render_template(
            "doctor_dashboard.html",
            consultations=consultations
        )


    except mysql.connector.Error as error:

        return f"""
        <h2>Database Error</h2>

        <p>{error}</p>
        """


    finally:

        if cursor:

            cursor.close()

        if connection:

            connection.close()


# =========================================================
# DOCTOR VIEW CONSULTATION
# =========================================================

@app.route(
    "/doctor_response/<int:consultation_id>"
)
def doctor_response(consultation_id):

    if session.get("role") != "doctor":

        return redirect(
            url_for("login")
        )


    connection = None
    cursor = None


    try:

        connection = get_db_connection()

        cursor = connection.cursor(
            dictionary=True
        )


        cursor.execute(
            """
            SELECT

                c.id,

                c.patient_message,

                c.status,

                c.doctor_advice,

                c.prescription,

                u.name AS patient_name,

                u.email AS patient_email,

                p.prediction,

                p.age,

                p.gender,

                p.bmi,

                p.knee_pain,

                p.stiffness,

                p.swelling,

                p.walking_difficulty,

                p.stairs_difficulty,

                p.previous_injury,

                p.physical_activity,

                p.family_history

            FROM consultations c

            JOIN users u
            ON c.user_id = u.id

            JOIN prediction_history p
            ON c.prediction_id = p.id

            WHERE c.id = %s
            """,
            (
                consultation_id,
            )
        )


        consultation_record = cursor.fetchone()


        if consultation_record is None:

            return "Consultation not found."


        return render_template(
            "doctor_response.html",
            consultation=consultation_record
        )


    except mysql.connector.Error as error:

        return f"""
        <h2>Database Error</h2>

        <p>{error}</p>
        """


    finally:

        if cursor:

            cursor.close()

        if connection:

            connection.close()


# =========================================================
# DOCTOR SENDS RESPONSE
# =========================================================

@app.route(
    "/send_doctor_response/<int:consultation_id>",
    methods=["POST"]
)
def send_doctor_response(
    consultation_id
):

    if session.get("role") != "doctor":

        return redirect(
            url_for("login")
        )


    doctor_advice = request.form.get(
        "doctor_advice",
        ""
    ).strip()


    prescription = request.form.get(
        "prescription",
        ""
    ).strip()


    if not doctor_advice:

        return """
        <h2>Please enter doctor's guidance.</h2>

        <a href="javascript:history.back()">
        Go Back
        </a>
        """


    connection = None
    cursor = None


    try:

        connection = get_db_connection()

        cursor = connection.cursor()


        # Save doctor's response

        cursor.execute(
            """
            UPDATE consultations

            SET

                doctor_id = %s,

                doctor_advice = %s,

                prescription = %s,

                status = 'Responded',

                consultation_date =
                CURRENT_TIMESTAMP

            WHERE id = %s
            """,
            (
                session["doctor_id"],
                doctor_advice,
                prescription,
                consultation_id
            )
        )


        connection.commit()


        return redirect(
            url_for(
                "doctor_dashboard"
            )
        )


    except mysql.connector.Error as error:

        return f"""
        <h2>Database Error</h2>

        <p>{error}</p>
        """


    finally:

        if cursor:

            cursor.close()

        if connection:

            connection.close()


# =========================================================
# PATIENT VIEW DOCTOR RESPONSE
# =========================================================

@app.route(
    "/view_doctor_response/<int:consultation_id>"
)
def view_doctor_response(
    consultation_id
):

    if session.get("role") != "patient":

        return redirect(
            url_for("login")
        )


    connection = None
    cursor = None


    try:

        connection = get_db_connection()

        cursor = connection.cursor(
            dictionary=True
        )


        cursor.execute(
            """
            SELECT

                c.*,

                p.prediction,

                p.age,

                p.gender,

                p.bmi,

                u.name AS patient_name,

                d.name AS doctor_name

            FROM consultations c

            JOIN prediction_history p
            ON c.prediction_id = p.id

            JOIN users u
            ON c.user_id = u.id

            LEFT JOIN doctors d
            ON c.doctor_id = d.id

            WHERE c.id = %s

            AND c.user_id = %s
            """,
            (
                consultation_id,
                session["user_id"]
            )
        )


        consultation_record = cursor.fetchone()


        if consultation_record is None:

            return "Consultation not found."


        return render_template(
            "view_doctor_response.html",
            consultation=consultation_record
        )


    except mysql.connector.Error as error:

        return f"""
        <h2>Database Error</h2>

        <p>{error}</p>
        """


    finally:

        if cursor:

            cursor.close()

        if connection:

            connection.close()


# =========================================================
# RUN APPLICATION
# =========================================================

if __name__ == "__main__":

    app.run(
        debug=True
    )