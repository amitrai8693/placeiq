import os

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TEST_DB_PATH = os.path.join(BACKEND_DIR, "test_placeiq_pytest.db")

if os.path.exists(TEST_DB_PATH):
    try:
        os.remove(TEST_DB_PATH)
    except OSError:
        pass

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH}"
os.environ["ENVIRONMENT"] = "development"
os.environ["ENV"] = "development"
os.environ["EMAIL_MODE"] = "console"
os.environ["BREVO_API_KEY"] = ""
os.environ["SEED_DEMO_DATA"] = "false"
os.environ["COOKIE_SECURE"] = "false"
