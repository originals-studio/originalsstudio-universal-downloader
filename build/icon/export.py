import heat
from PIL import Image
from pathlib import Path
A=str(Path(__file__).resolve().parents[2]/'app/assets')+'/'; L=Image.LANCZOS
big=heat.make('F',1024,2); big.resize((512,512),L).save(A+'icon.png',optimize=True)
big.save(A+'icon.icns',append_images=[big.resize((s,s),L) for s in (16,32,64,128,256,512)])
sizes=[256,128,96,64,48,40,32,24,20,16]; ims=[big.crop((98,98,926,926)).resize((s,s),L) for s in sizes]  # Windows draws icons without a margin
ims[0].save(A+'icon.ico',format='ICO',sizes=[(s,s) for s in sizes],append_images=ims[1:])
