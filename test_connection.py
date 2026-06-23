"""Minimal MongoDB Atlas connection test."""
import asyncio
import sys

async def main():
    try:
        from config import get_settings
        settings = get_settings()
        print("CONFIG OK - MONGODB_URL loaded")
        print(f"URL starts with: {settings.MONGODB_URL[:30]}...")
    except Exception as e:
        print(f"CONFIG FAIL: {e}")
        sys.exit(1)

    try:
        from motor.motor_asyncio import AsyncIOMotorClient
        client = AsyncIOMotorClient(settings.MONGODB_URL, serverSelectionTimeoutMS=10000)
        db = client.get_database()
        print(f"DB name: {db.name}")
        
        result = await client.admin.command("ping")
        print(f"PING OK: {result}")
        
        collections = await db.list_collection_names()
        print(f"Collections: {collections}")
        
        # Test write
        r = await db.test_collection.insert_one({"test": True})
        print(f"WRITE OK: {r.inserted_id}")
        
        # Test read
        doc = await db.test_collection.find_one({"_id": r.inserted_id})
        print(f"READ OK: {doc is not None}")
        
        # Cleanup
        await db.test_collection.delete_one({"_id": r.inserted_id})
        print("CLEANUP OK")
        
        client.close()
        print("ALL TESTS PASSED")
        
    except Exception as e:
        print(f"MONGODB FAIL: {e}")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
