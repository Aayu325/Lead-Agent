import os
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient  #Motor Python ki MongoDB driver library hai, jo asynchronous database operations support karti hai.
                                                   
load_dotenv()

MONGO_URI = os.getenv("MONGO_URI")
DB_NAME = os.getenv("DB_NAME")

client = AsyncIOMotorClient(MONGO_URI)   #AsyncIOMotorClient ka kaam MongoDB database ke saath asynchronous connection establish karna hai.
db = client[DB_NAME]