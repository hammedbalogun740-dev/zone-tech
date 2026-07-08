from datetime import datetime, timedelta
import os
import traceback
from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from flask_login import LoginManager, login_required, login_user, logout_user
import secrets


from flask_sqlalchemy import SQLAlchemy
import psycopg2
from db import db
from form import LoginForm
from forms import Logins
from model import ResetPasswordToken, User, OTPToken, db
from werkzeug.security import generate_password_hash, check_password_hash

from flask_mail import Mail, Message




from dotenv import load_dotenv

from utils import generate_random_otp, send_registration_mail


import psycopg2



load_dotenv() 






# app = Flask(__name__)
# app.config['SECRET_KEY'] = os.getenv("SECRET_KEY")


# app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv("DB_URI")
# app.config['SQLALCHEMY_DATABASE_URL'] = True
# app.config['MAIL_PORT'] = 587
# app.config['MAIL_USE_TLS'] = True
# app.config['MAIL_USERNAME'] = os.getenv("DEFAULT_EMAIL")
# app.config['MAIL_PASSWORD'] = os.getenv("EMAIL_PASSWORD")
# app.config['MAIL_DEFAULT_SENDER'] = os.getenv("DEFAULT_EMAIL")


app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv("SECRET_KEY")
 




app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DB_URI")
app.config['MAIL_SERVER'] = "smtp.gmail.com"
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_TIMEOUT'] = 10
app.config['MAIL_USERNAME'] = os.getenv("DEFAULT_EMAIL")
app.config['MAIL_PASSWORD'] = os.getenv("EMAIL_PASSWORD")
app.config['MAIL_DEFAULT_SENDER'] = os.getenv("DEFAULT_EMAIL")

mail = Mail(app)

login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message_category = "danger"
db.init_app(app)


with app.app_context():
    db.create_all()


OTP_LIFESPAN_MINUTES = 10


@login_manager.user_loader
def get_user(pk):
    return User.query.filter_by(id=int(pk)).first()




@app.route('/')
def index():
    return render_template("index.html")



# @app.route('/register' ,methods=['GET', 'POST'])
# def register():
#     form = Logins()

    
#     if form.validate_on_submit():
#         email = form.email.data.lower()
#         name = form.full_name.data
#         password = form.password.data

#         user = User(email=email, username=name, password=generate_password_hash(password))
#         _new_otp = generate_random_otp(5)
#         token = OTPToken(
#             token=_new_otp,expires_at=datetime.now() + timedelta(minutes=OTP_LIFESPAN_MINUTES),
#             user=user
#         )

        

#         msg = Message(
#             subject=f"Verify Account: Your OTP is {_new_otp}",
#             body=f"Welcome\nYour OTP is {token.token}",
#             recipients=[user.email]
#         )
        
#         html_text = render_template(
#             "email/verify-email.html",
#             username=user.username,
#             otp=token.token
#         )
        

#         msg.html = html_text
        
#         # mail.send(msg)

#         db.session.add_all([user, token])
#         db.session.commit()

    
#         session['user_being_verified'] = user.id

#         flash ("Sign up success", category="success")

#         return redirect(url_for('verify_otp'))

#     return render_template("register.html", form=form)


@app.route("/register", methods=['POST','GET'])
def register():
    
    form = Logins()
    
    if form.validate_on_submit():
        email = form.email.data.lower()
        name = form.full_name.data
        password = form.password.data

        user = User(email=email, username=name, password=generate_password_hash(password))
        __new_otp = generate_random_otp(5)
        token = OTPToken(
        token = __new_otp,
        expires_at = datetime.now() + timedelta(minutes=OTP_LIFESPAN_MINUTES),
        user= user   
        )


        db.session.add_all([user,token])
        db.session.commit()
        session["user_being_verified"] = user.id

        msg= Message(
            subject=f"Verifiy Account: Your OTP is {__new_otp}",
            body=f"Welcome\nYour OTP is {token.token} ",
            recipients=[user.email]
        )
        html_text = render_template("email/verify-email.html", user=user.username,  otp=token.token)
        msg.html = html_text
        # print("MAIL_USERNAME:", app.config['MAIL_USERNAME'])
        # print("MAIL_PASSWORD:", app.config['MAIL_PASSWORD'])
        
        # mail.send(msg)
        try:
            brevo_response = send_registration_mail(
                to=user.email,
                username=user.username,
                otp=__new_otp,
                html_content=html_text
            )
            
            
            
        except Exception as e:
            flash("Account created but there was an error  sending the email", category="danger")
            print("An error occured while sending")
            traceback.print_exc()
            return redirect(url_for('register'))
        
    
        session['user_being_verified'] = user.id

        flash ("Sign up success. Verify your OTP", category="success")
        return redirect(url_for("verify_otp"))
    return render_template("register.html", form=form)



@app.route("/login", methods=["GET", "POST"])
def login():
    form = LoginForm()

    if form.validate_on_submit():
        email = form.email.data.lower()
        password = form.password.data

        user = User.query.filter_by(email=email).first()
        if  user is None:
            flash("Invalid email or password")
        else:
            if check_password_hash(user.password, password):
                login_user(user)
                flash(f"Welcome {user.username}👍", category="success")
                return redirect(url_for('dashboard'))
            else:
                flash("Invalid password or email")

        

        # return redirect(url_for('dashboard'))
    
    return render_template("login.html", form=form)

@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html")

        
@app.get('/logout')
@login_required
def logout():
    logout_user()
    flash("Log out success", category="success")
    return redirect(url_for('login'))

        
@app.route('/verify-otp', methods=['GET', 'POST'])
def verify_otp():
    if request.method == 'POST':
        token = request.form.get('token')

        user_id = session.get('user_being_verified')

        if user_id is None:
            flash("Invalid request", "danger")
            return abort(400)
        
        user = User.query.get(user_id)

        otp_token = OTPToken.query.filter_by(token=token, user_id=user_id).first()

        if otp_token:
            # if token HAS NOT EXPIRED
            if not otp_token.is_used and otp_token.expires_at > datetime.now():
                otp_token.user.is_verified = True
                otp_token.is_used = True


                db.session.add(otp_token)
                db.session.commit()
                
                session.pop("user_being_verified")

                flash("OTP is verified", category="success")
                login_user(user)
                return redirect(url_for('dashboard'))
            flash("Token has been used or expired", category="danger")
            return render_template("verify-otp.html")
        flash("Invalid OTP token", category="danger")


    return render_template("verify-otp.html") 






@app.route("/reset-password", methods=["GET", "POST"])
def reset_password():
    if request.method == "POST":
        new_password = request.form.get("password")

        user = User.query.filter_by(email=session.get("reset_email")).first()

        if user:
            user.password = generate_password_hash(new_password)

            db.session.commit()

            flash("Password changed successfully. You can now login.", "success")
            return redirect(url_for("login"))

    return render_template("new-password-reset.html")   


@app.route("/verify-password-reset-otp", methods=['GET', 'POST'])
def password_reset():
    if request.method == 'POST':
        token =request.form.get('token')

        user_id = session.get('user_being_verified')
        if user_id is None:
            flash("Invalid request", category="danger")
            return abort(400)
        user = User.query.get(user_id)
        
        

        
        reset_password_token = ResetPasswordToken.query.filter_by(token=token, user_id=user_id).first()



        # if otp_token and not otp_token.is_expired:
        #     otp_token.is_used = True
        #     otp_token.user.is_verified = True
        #     db.session.add(otp_token)
        #     db.session.commit()

        if reset_password_token:
            # IF TOKEN HAS NOT EXPIRED
            if not reset_password_token.is_used and reset_password_token.expires_at > datetime.now():
                
                reset_password_token.is_used = True

                db.session.add(reset_password_token)
                db.session.commit()
                
                session.pop("user_being_verified")
                session['reset_email'] = reset_password_token.user.email
                flash("Reset Password OTP verify", category="success")
                
                return redirect(url_for("reset_password"))
            
            
            flash("Reset password Token has been used or expired", category="danger")
            return render_template("reset-password-verification.html")
        flash("Invalid OTP token", category="danger")
       

    return render_template("reset-password-verification.html")

@app.route("/forget-password", methods=['POST', 'GET'])
def forget_password():
    if request.method == 'POST':
        email = request.form.get('email')
        user = User.query.filter_by(email=email).first()
        if user:
            _new_otp = generate_random_otp(5)
            token = ResetPasswordToken(
                token = _new_otp,
                expires_at = datetime.now() + timedelta(minutes=OTP_LIFESPAN_MINUTES),
                user = user
            )
            db.session.add_all([ token])
            db.session.commit()

            msg = Message(
                subject=f"Verify  reset password : Your OTP is {_new_otp}",
                body=f"Welcome\nYour password reset OTP is {token.token} ",
                recipients=[user.email]
            )
            html_text = render_template("email/reset-password.html", username=user.username, otp=token.token)

            msg.html = html_text
            # mail.send(msg)
            session['user_being_verified'] = user.id
            flash ("OTP verified successfully. You can now reset your password.", "success")
            return redirect(url_for('password_reset'))

            

            
            
        else:
            flash("Email not found","danger")

    return render_template("forgot_password.html")



if __name__ == '__main__':
    app.run(debug=True)