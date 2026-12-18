import csv
from pathlib import Path
places = ['hot air balloons over Cappadocia','white terraces of Pamukkale','the Bosphorus and Istanbul ferries','snowy Palandoken in Erzurum','Izmir bay at sunset','the ancient library of Ephesus','Lake Van and Akdamar Island','the misty tea hills of Rize','turquoise Oludeniz lagoon','the stone houses of Mardin']
def prepare(src):
    with open(src,encoding='utf8',newline='') as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==len({r['id'] for r in rows})==200
    for i,r in enumerate(rows):
        gift=r['wishlist'].split(',')[0].strip().lower().removeprefix('a ')
        gift={'lego set':'interlocking toy bricks','filament':'a colorful spool of 3D printer filament','patterns':'sewing patterns','tracks':'toy train tracks','unicorns':'toy unicorns','dinosaurs':'toy dinosaurs','tech gadgets':'a small tablet','sports equipment':'a tennis racket','design software':'a drawing tablet with colorful shapes'}.get(gift,gift)
        where=places[i%10]
        shade=['amber','indigo','teal','coral','emerald'][i//10%5]
        r.update(wish=gift,greeting=f"Dear {r['name']}, your adventure with {gift} begins here. Imagine {where} and see where your curiosity takes you!",
                 prompt=f"Watercolor storybook illustration, one {r['age']}-year-old named {r['name']} wearing {shade}, visibly using this gift in the foreground: {gift}. Clear view of the gift and the action. Behind them, {where}, Türkiye. Soft gouache textures, luminous sky, square composition. No lettering, logos or watermark.")
    with open('orders.csv','w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
if __name__=='__main__':
    prepare(Path('../../examples/mediafactory/data/kids.csv'))
