def stage(src,work,patches=()):
    from pmunity import android_data
    import shutil, zipfile
    out=work/'stage'
    args=['--src',str(work/'converted'),'--pkg',str(work/'player'),'--out',str(out),'--name','bzzzt',
          '--mono-etc',str(src/'MonoBleedingEdge/etc'),'--package','com.portlandia.bzzzt',
          '--graphics-apis','11','--mt-rendering','on','--blit','never','--swappy','off','--min-sdk','22','--min-gles','3.0','--pack','all']
    for p in list(patches)+sorted((work/'bcl').glob('*.dll')):args+=['--managed-file',str(p)]
    android_data.main(args)
    game=out/'zip'
    (game/'lib').mkdir(exist_ok=True)
    for p in (work/'player').rglob('*.so'):
        if p.parent.name=='armeabi-v7a':
            shutil.copyfile(p,game/'lib'/p.name)
    shutil.copyfile(game/'lib/libmonobdwgc-2.0.so',game/'lib/libmono.so')
    with zipfile.ZipFile(game/'bzzzt.apk') as z:
        assert not z.testzip()
    return game
