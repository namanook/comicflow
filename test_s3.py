import os
from dotenv import load_dotenv
import boto3
from io import BytesIO
from PIL import Image

load_dotenv()

# Test S3 connection
try:
    s3_client = boto3.client(
        "s3",
        aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
        aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
        region_name=os.getenv("AWS_REGION"),
    )
    
    bucket = os.getenv("S3_BUCKET")
    
    print("Testing S3 connection...")
    print(f"Bucket: {bucket}")
    print(f"Region: {os.getenv('AWS_REGION')}")
    
    # Try to list bucket (read permission test)
    try:
        response = s3_client.head_bucket(Bucket=bucket)
        print(f"✅ Bucket access successful!")
        print(f"   Response: {response}")
    except Exception as e:
        print(f"❌ Bucket access failed: {e}")
    
    # Try to upload a test image
    print("\nTesting image upload...")
    test_img = Image.new('RGB', (100, 100), color='red')
    buf = BytesIO()
    test_img.save(buf, format='PNG')
    buf.seek(0)
    
    test_key = "test/test_upload.png"
    try:
        s3_client.put_object(
            Bucket=bucket,
            Key=test_key,
            Body=buf.getvalue(),
            ContentType="image/png",
            ACL="public-read"
        )
        
        test_url = f"https://{bucket}.s3.{os.getenv('AWS_REGION')}.amazonaws.com/{test_key}"
        print(f"✅ Upload successful!")
        print(f"   URL: {test_url}")
        
        # Try to delete test file
        s3_client.delete_object(Bucket=bucket, Key=test_key)
        print(f"✅ Cleanup successful")
        
    except Exception as e:
        print(f"❌ Upload failed: {e}")
        
except Exception as e:
    print(f"Error: {e}")
