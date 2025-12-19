from app.services.mongo_service import MongoService
mongo = MongoService()

project = mongo.get_project('694237c736f60ea22bd0f82f')

if project:
    print('=== PROJECT STATUS ===')
    print(f"Status: {project.get('status')}")
    print(f"\n=== CHARACTERS ({len(project.get('characters', []))}) ===")
    for char in project.get('characters', []):
        print(f"  {char['name']}:")
        print(f"    image: {char.get('image_url', 'NO URL')[:80]}...")
        print(f"    thumb: {char.get('thumb_url', 'NO URL')[:80]}...")
    
    print(f"\n=== PANELS ({len(project.get('panels', []))}) ===")
    for panel in project.get('panels', [])[:5]:
        print(f"  {panel['panel_id']}:")
        print(f"    image: {panel.get('image_url', 'NO URL')[:80]}...")
        print(f"    thumb: {panel.get('thumb_url', 'NO URL')[:80]}...")
    
    print(f"\n=== PDF ===")
    print(f"  URL: {project.get('pdf_url', 'NOT GENERATED YET')}")
else:
    print('Project not found')
