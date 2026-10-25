"""A tall spark must not shorten the horizontal beam or remove its clear frame."""
from PIL import Image,ImageDraw
from resize_relic_vfx import raster


def main():
    raw=Image.new('RGBA',(200,100));draw=ImageDraw.Draw(raw)
    draw.line((75,50,125,50),fill='white',width=14)
    draw.rectangle((99,5,101,95),fill='blue')
    asset=dict(name='fixture',frames=1,width=32,height=32,playback='반복',kind='연쇄 연결광')
    legacy,_=raster(raw,asset,80,10)
    fixed,frames=raster(raw,asset,80,10,endpoint_fit=True)
    assert legacy.getbbox()[2]-legacy.getbbox()[0]<40
    assert fixed.getbbox()[0]==2 and fixed.getbbox()[2]==78
    assert (255,255,255,255) in fixed.get_flattened_data()
    assert set(fixed.getchannel('A').get_flattened_data())=={0,255}
    strip=Image.new('RGBA',(400,100));strip.paste(raw,(0,0))
    asset.update(frames=2,playback='1회')
    _,frames=raster(strip,asset,80,10,endpoint_fit=True)
    assert frames[0].getbbox() and not frames[1].getbbox()
    print('PASS: tall spark, full beam span, opaque colour, binary alpha, terminal clear')


if __name__=='__main__':main()
