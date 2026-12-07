from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import StringField, PasswordField, SubmitField
from wtforms.validators import InputRequired, Email, Length


class RegisterForm(FlaskForm):
    email = StringField('Email', validators=[InputRequired(), Email(), Length(max=50)])
    password = PasswordField('Password', validators=[InputRequired(), Length(min=4)])
    submit = SubmitField('Register')


class LoginForm(FlaskForm):
    email = StringField('Email', validators=[InputRequired(), Email()])
    password = PasswordField('Password', validators=[InputRequired()])
    submit = SubmitField('Login')


class ProfileForm(FlaskForm):
    display_name = StringField('Display Name',
                               validators=[InputRequired(), Length(min=2, max=100)])
    picture = FileField('Profile Picture',
                        validators=[FileAllowed(['jpg', 'jpeg', 'png'],
                                                'Images only (.jpg, .jpeg, .png)!')])
    submit = SubmitField('Save Profile')
