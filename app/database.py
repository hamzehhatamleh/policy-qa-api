




import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session


load_dotenv()



DB_URL = os.getenv("DB_URL")



engine = create_engine(DB_URL)




class Base(DeclarativeBase):
    pass





def get_db():
    with Session(engine) as session:
        yield session