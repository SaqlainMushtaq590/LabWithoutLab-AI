import sys
from agents.vision_agent import detect_materials_from_image

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python test_vision.py <path_to_image>")
        print("Example: python test_vision.py sample_materials.jpg")
        sys.exit(1)

    image_path = sys.argv[1]
    print(f"Scanning image: {image_path} ...")

    result = detect_materials_from_image(image_path)

    print("\n=== DETECTED MATERIALS ===")
    for item in result.materials:
        print(f"- {item.name} (qty: {item.quantity})")
    print("NOTES:", result.notes)
