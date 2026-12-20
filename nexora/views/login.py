
# nexora/views/login.py

import streamlit as st

from nexora import auth, session


def render():

    auth.initialize_database()

    st.markdown("""
    <style>
    #MainMenu, footer, header {visibility:hidden;}

    [data-testid="stSidebar"] {display:none;}

    .stApp {
        background:
        radial-gradient(ellipse at 80% 20%, #500080 0%, transparent 45%),
        radial-gradient(ellipse at 15% 85%, #27105a 0%, transparent 50%),
        linear-gradient(135deg, #080511, #16052d, #080511);
        color:white;
    }

    .block-container {
        max-width:1100px;
        padding-top:3rem;
    }

    .st-key-nexora_login_card {
        background:rgba(24,12,43,.78);
        backdrop-filter:blur(22px);
        border:1px solid rgba(190,120,255,.3);
        border-radius:25px;
        padding:35px 38px 28px;
        box-shadow:0 15px 60px rgba(0,0,0,.55);
    }

    .logo {
        text-align:center;
        font-size:30px;
        font-weight:800;
        color:#d9a5ff;
        letter-spacing:3px;
    }

    .logo-icon {
        text-align:center;
        font-size:35px;
        color:#c78aff;
    }

    .welcome {
        text-align:center;
        color:white;
        font-size:27px;
        font-weight:700;
        margin-top:15px;
    }

    .subtitle {
        text-align:center;
        color:#c6b8d8;
        font-size:14px;
        margin-bottom:25px;
    }

    /* ---- inputs: one dark style for text AND password fields, incl. browser autofill ---- */
    .st-key-nexora_login_card [data-testid="stTextInput"] label {
        display:block!important;
        margin-bottom:4px;
    }
    .st-key-nexora_login_card [data-testid="stTextInput"] [data-baseweb="input"],
    .st-key-nexora_login_card [data-testid="stTextInput"] [data-baseweb="base-input"] {
        background:#140a25!important;
        border:1px solid rgba(190,130,255,.4)!important;
        border-radius:10px!important;
        overflow:hidden;
    }
    .st-key-nexora_login_card [data-testid="stTextInput"] [data-baseweb="input"]:focus-within {
        border-color:#b45cff!important;
        box-shadow:0 0 12px rgba(160,60,255,.45)!important;
    }
    .st-key-nexora_login_card [data-testid="stTextInput"] input {
        background:transparent!important;
        color:#fff!important;
        -webkit-text-fill-color:#fff!important;
        caret-color:#bd65ff!important;
        border:0!important;
        box-shadow:none!important;
        height:48px;
    }
    .st-key-nexora_login_card [data-testid="stTextInput"] input::placeholder {
        color:#a99ab9!important;
        -webkit-text-fill-color:#a99ab9!important;
        opacity:1!important;
    }
    /* Chrome / Edge / Safari paint autofilled fields pale: cover that with an inset dark fill */
    .st-key-nexora_login_card [data-testid="stTextInput"] input:-webkit-autofill,
    .st-key-nexora_login_card [data-testid="stTextInput"] input:-webkit-autofill:hover,
    .st-key-nexora_login_card [data-testid="stTextInput"] input:-webkit-autofill:focus,
    .st-key-nexora_login_card [data-testid="stTextInput"] input:-webkit-autofill:active {
        -webkit-box-shadow:0 0 0 1000px #140a25 inset!important;
        box-shadow:0 0 0 1000px #140a25 inset!important;
        -webkit-text-fill-color:#fff!important;
        caret-color:#bd65ff!important;
        transition:background-color 9999s ease-in-out 0s;
    }
    /* Firefox */
    .st-key-nexora_login_card [data-testid="stTextInput"] input:autofill {
        box-shadow:0 0 0 1000px #140a25 inset!important;
        -webkit-text-fill-color:#fff!important;
    }
    /* Streamlit's own show / hide password button */
    .st-key-nexora_login_card [data-testid="stTextInput"] button {
        background:transparent!important;
        border:0!important;
        box-shadow:none!important;
        color:#c9b2e8!important;
    }
    .st-key-nexora_login_card [data-testid="stTextInput"] button:hover {
        color:#fff!important;
        background:rgba(255,255,255,.08)!important;
    }
    .st-key-nexora_login_card [data-testid="stTextInput"] button svg {
        fill:currentColor!important;
        color:inherit!important;
    }

    .st-key-nexora_login_card label,
    .st-key-nexora_login_card [data-testid="stCheckbox"] label,
    .st-key-nexora_login_card [data-testid="stCheckbox"] p {
        color:#e6d8f5!important;
    }

    .st-key-nexora_login_card button[kind="primary"] {
        background:linear-gradient(90deg,#942aff,#5510c9)!important;
        color:white!important;
        border:none!important;
        border-radius:12px!important;
        height:48px;
        font-weight:700;
    }

    .st-key-nexora_login_card button[kind="secondary"] {
        background:rgba(255,255,255,.06)!important;
        color:#dfc9ff!important;
        border:1px solid rgba(190,130,255,.3)!important;
        border-radius:10px!important;
    }

    /* every secondary button on the card (forgot password, back, create account) */
    .st-key-nexora_login_card .stButton button,
    .st-key-nexora_login_card [data-testid="stBaseButton-secondary"] {
        background:rgba(255,255,255,.06)!important;
        color:#dfc9ff!important;
        border:1px solid rgba(190,130,255,.3)!important;
        border-radius:10px!important;
        height:44px;
    }
    .st-key-nexora_login_card .stButton button:hover {
        border-color:#b45cff!important;
        color:#fff!important;
    }
    .st-key-nexora_login_card [data-testid="stFormSubmitButton"] button,
    .st-key-nexora_login_card [data-testid="stBaseButton-primaryFormSubmit"],
    .st-key-nexora_login_card [data-testid="stBaseButton-primary"] {
        background:linear-gradient(90deg,#942aff,#5510c9)!important;
        color:#fff!important;
        border:none!important;
        border-radius:12px!important;
        height:48px;
        font-weight:700;
    }

    @media (max-width: 900px) {
        .block-container { padding-left:1rem!important; padding-right:1rem!important; }
        .st-key-nexora_login_card { padding:26px 20px 22px; }
    }

    .footer-text {
        text-align:center;
        color:#9682b1;
        font-size:12px;
        margin-top:25px;
    }
    </style>
    """, unsafe_allow_html=True)

    left, center, right = st.columns([1, 1.5, 1])

    with center:

        with st.container(key="nexora_login_card"):

            st.markdown(
                '<div class="logo-icon">⌘</div>',
                unsafe_allow_html=True
            )

            st.markdown(
                '<div class="logo">NEXORA AI</div>',
                unsafe_allow_html=True
            )

            mode = st.session_state.get("login_mode", "login")

            if mode == "signup":

                st.markdown(
                    '<div class="welcome">Create Account</div>',
                    unsafe_allow_html=True
                )

                st.markdown(
                    '<div class="subtitle">Join NEXORA AI</div>',
                    unsafe_allow_html=True
                )

                with st.form("signup_form"):

                    name = st.text_input(
                        "Full name",
                        placeholder="Enter your full name"
                    )

                    email = st.text_input(
                        "Email address",
                        placeholder="Enter your email"
                    )

                    password = st.text_input(
                        "Password",
                        type="password",
                        placeholder="Minimum 8 characters"
                    )

                    confirm = st.text_input(
                        "Confirm password",
                        type="password",
                        placeholder="Re-enter password"
                    )

                    submitted = st.form_submit_button(
                        "CREATE ACCOUNT",
                        type="primary",
                        use_container_width=True
                    )

                    if submitted:

                        if not all([
                            name.strip(),
                            email.strip(),
                            password,
                            confirm
                        ]):
                            st.error("Please fill in all fields.")

                        elif not auth.is_valid_email(email):
                            st.error("Enter a valid email address.")

                        elif password != confirm:
                            st.error("Passwords do not match.")

                        else:
                            success, message = auth.register_user(
                                name, email, password
                            )

                            if success:
                                st.session_state.login_notice = (
                                    message + " Sign in with your new account."
                                )
                                st.session_state.login_mode = "login"
                                st.rerun()
                            else:
                                st.error(message)

                if st.button("Back to Login", use_container_width=True):
                    st.session_state.login_mode = "login"
                    st.rerun()

            elif mode == "forgot":

                st.markdown(
                    '<div class="welcome">Forgot Password?</div>',
                    unsafe_allow_html=True
                )

                st.info(
                    "Password recovery by email requires SMTP "
                    "configuration. Do not enter a new password here "
                    "without verifying ownership of the email account."
                )

                if st.button("Back to Login", use_container_width=True):
                    st.session_state.login_mode = "login"
                    st.rerun()

            else:

                st.markdown(
                    '<div class="welcome">Welcome Back</div>',
                    unsafe_allow_html=True
                )

                st.markdown(
                    '<div class="subtitle">'
                    'Sign in to continue your AI project planning journey'
                    '</div>',
                    unsafe_allow_html=True
                )

                if st.session_state.get("login_notice"):
                    st.success(st.session_state.pop("login_notice"))

                with st.form("nexora_login_form"):

                    email = st.text_input(
                        "Email address",
                        placeholder="Enter your email address",
                        key="login_email"
                    )

                    password = st.text_input(
                        "Password",
                        placeholder="Enter your password",
                        type="password",
                        key="login_password"
                    )

                    remember = st.checkbox("Remember me")

                    submitted = st.form_submit_button(
                        "LOGIN",
                        use_container_width=True,
                        type="primary"
                    )

                    if submitted:

                        if not email.strip() or not password:
                            st.error("Enter your email and password.")

                        elif not auth.is_valid_email(email):
                            st.error("Enter a valid email address.")

                        else:
                            user = auth.authenticate_user(
                                email, password
                            )

                            if user:

                                session.clear_user_state()
                                st.session_state.user = user
                                st.session_state.user_email = user["email"]
                                st.session_state.authenticated = True
                                st.session_state.remember_me = remember

                                next_page = st.session_state.get(
                                    "after_login", "dashboard"
                                )

                                st.session_state.page = next_page
                                st.session_state.login_mode = "login"

                                st.rerun()

                            else:
                                st.error(
                                    "Incorrect email or password. "
                                    "Please check your credentials."
                                )

                st.divider()

                col1, col2 = st.columns(2)

                with col1:
                    if st.button(
                        "Forgot Password?",
                        use_container_width=True
                    ):
                        st.session_state.login_mode = "forgot"
                        st.rerun()

                with col2:
                    if st.button(
                        "Create Account",
                        use_container_width=True
                    ):
                        st.session_state.login_mode = "signup"
                        st.rerun()

            st.markdown(
                '<div class="footer-text">'
                'NEXORA AI · From Idea to Execution'
                '</div>',
                unsafe_allow_html=True
            )
