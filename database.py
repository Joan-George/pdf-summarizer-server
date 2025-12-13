from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

# Use PostgreSQL for simplicity, stored in a file named 'pdf_qa'
SQLALCHEMY_DATABASE_URL = "postgresql://postgres:root@localhost/pdf_qa"

# Create the SQLAlchemy engine. 'connect_args' is needed for PostgreSQL
# to allow multiple threads to interact with the database.
engine = create_engine(
    SQLALCHEMY_DATABASE_URL
)

# Create a SessionLocal class to get a new session for each request using PostgreSQL
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class for all models
Base = declarative_base()

# Dependency function to get and close the DB session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()