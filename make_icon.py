"""Build the original PokéDeck application icon (not a game logo)."""
from PIL import Image, ImageDraw
from pathlib import Path
size=512
im=Image.new("RGBA",(size,size),(0,0,0,0))
d=ImageDraw.Draw(im)
d.rounded_rectangle((14,14,498,498),radius=105,fill="#132226",outline="#365851",width=10)
d.arc((65,65,447,447),start=205,end=328,fill="#70ecd2",width=13)
d.arc((65,65,447,447),start=25,end=148,fill="#70ecd2",width=13)
d.ellipse((111,111,401,401),fill="#70ecd2",outline="#c4fff2",width=9)
d.rectangle((112,233,400,279),fill="#132226")
d.ellipse((205,205,307,307),fill="#132226",outline="#d5fff4",width=12)
d.ellipse((234,234,278,278),fill="#70ecd2")
for x in (72,440):
    d.rounded_rectangle((x-8,248,x+8,264),radius=4,fill="#d5fff4")
im.save("pokedeck.ico",sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
