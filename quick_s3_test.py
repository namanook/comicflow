from dotenv import load_dotenv
import os
load_dotenv()

# Print actual env values being used
print("Environment check:")
print(f"AWS_ACCESS_KEY_ID: {os.getenv('AWS_ACCESS_KEY_ID')}")
print(f"AWS_SECRET_ACCESS_KEY: {os.getenv('AWS_SECRET_ACCESS_KEY')[:10]}..." if os.getenv('AWS_SECRET_ACCESS_KEY') else "None")
print(f"AWS_REGION: {os.getenv('AWS_REGION')}")
print(f"S3_BUCKET: {os.getenv('S3_BUCKET')}")

import boto3

# Test direct boto3 call
s3 = boto3.client(
    "s3",
    aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
    aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
    region_name=os.getenv("AWS_REGION"),
)

bucket = os.getenv("S3_BUCKET")

print(f"\nTesting bucket: {bucket}")

try:
    # Test list
    response = s3.list_objects_v2(Bucket=bucket, MaxKeys=1)
    print(f"✅ List successful!")
    
    # Test upload
    s3.put_object(
        Bucket=bucket,
        Key="test/quick_test.txt",
        Body=b"test content",
        ContentType="text/plain",
        ACL="public-read"
    )
    print(f"✅ Upload successful!")
    
    # Delete test
    s3.delete_object(Bucket=bucket, Key="test/quick_test.txt")
    print(f"✅ Delete successful!")
    
    print(f"\n🎉 All S3 operations working!")
    
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
