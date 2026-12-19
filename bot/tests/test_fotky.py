import io
from PIL import Image
from bot import fotky

def test_je_fotka():
    assert not fotky.je_fotka(Image.new("RGB", (800, 600), (128, 128, 128)))   # prázdna sivá
    assert not fotky.je_fotka(Image.new("RGB", (110, 83), (0, 0, 0)))          # malý náhľad
    im = Image.linear_gradient("L").resize((800, 600)).convert("RGB")
    assert fotky.je_fotka(im)
