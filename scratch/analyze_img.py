from PIL import Image

img_path = r"C:\Users\vikas_kvbdg9z\.gemini\antigravity\brain\eda837b5-613f-496c-ac9e-a76aaee10d63\media__1779442870844.png"
img = Image.open(img_path)
width, height = img.size

# Sample left side (e.g. 1/4 of width)
left_pixel = img.getpixel((width // 4, height // 2))
# Sample right side (e.g. 3/4 of width)
right_pixel = img.getpixel((3 * width // 4, height // 2))

def to_hex(rgb):
    return '#{:02x}{:02x}{:02x}'.format(rgb[0], rgb[1], rgb[2])

print(f"Left pixel RGB: {left_pixel}, Hex: {to_hex(left_pixel)}")
print(f"Right pixel RGB: {right_pixel}, Hex: {to_hex(right_pixel)}")
