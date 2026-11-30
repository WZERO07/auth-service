import os

from dotenv import load_dotenv

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise ValueError(RuntimeError("SECRET_KEY environment variable is not set. Please set it in your .env file or environment variables."))

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise ValueError(RuntimeError("DATABASE_URL environment variable is not set. Please set it in your .env file or environment variables."))
