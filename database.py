import json
import logging
from motor.motor_asyncio import AsyncIOMotorClient
from config import get_settings
from agent.report_schema import FinancialReport
from security.encryption import FernetEncryptor

logger = logging.getLogger(__name__)

settings = get_settings()

# Lazy initialize MongoDB client
client = None
db = None

def init_db():
    global client, db
    if client is None:
        try:
            client = AsyncIOMotorClient(settings.MONGODB_URL)
            db = client.get_database() # Uses the default database from the URL, e.g., finagent
            logger.info("MongoDB initialized successfully.")
        except Exception as e:
            logger.error(f"Failed to connect to MongoDB: {e}")

async def save_report(report: FinancialReport):
    """Saves a generated FinancialReport to the MongoDB database."""
    if db is None:
        logger.warning("MongoDB not initialized, skipping save.")
        return

    try:
        report_dict = report.model_dump()
        
        # We can optionally still use Fernet encryption for the raw JSON backup
        encrypted_json = FernetEncryptor.encrypt(report.model_dump_json())
        
        document = {
            "query": report.query,
            "tickers": report.tickers,
            "date_generated": report.date_generated,
            "confidence": report.confidence,
            "report_json": encrypted_json,  # Store the encrypted version
            "report_data": report_dict,     # Store the native document for querying
        }
        
        await db.reports.insert_one(document)
        logger.info(f"Report saved to MongoDB (Query: {report.query})")
    except Exception as e:
        logger.error(f"Failed to save report to MongoDB: {e}")

async def get_all_reports():
    """Retrieves all past reports from MongoDB."""
    if db is None:
        return []

    try:
        # Fetch the latest 50 reports
        cursor = db.reports.find().sort("_id", -1).limit(50)
        docs = await cursor.to_list(length=50)
        
        result = []
        for doc in docs:
            try:
                # Decrypt the original JSON dump as per the existing logic
                decrypted_json = FernetEncryptor.decrypt(doc['report_json'])
                report_data = json.loads(decrypted_json)
                
                # Convert MongoDB's _id ObjectId to a string db_id
                report_data['db_id'] = str(doc['_id'])
                result.append(report_data)
            except Exception as e:
                logger.error(f"Error parsing report {doc.get('_id')}: {e}")
                
        return result
    except Exception as e:
        logger.error(f"Failed to fetch reports: {e}")
        return []

async def get_report_by_id(report_id: str):
    """Fetches a specific report by its MongoDB ObjectId."""
    if db is None:
        return None

    try:
        from bson import ObjectId
        doc = await db.reports.find_one({"_id": ObjectId(report_id)})
        if doc is None:
            return None
            
        decrypted_json = FernetEncryptor.decrypt(doc['report_json'])
        report_data = json.loads(decrypted_json)
        report_data['db_id'] = str(doc['_id'])
        return report_data
    except Exception as e:
        logger.error(f"Failed to fetch report {report_id}: {e}")
        return None
