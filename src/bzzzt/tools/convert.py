def convert(data, work, hlslcc, threads, status=print, *, optimize=True):
    from pmunity import textures, settings, quality, unity_version
    from pmunity.job import Job
    from pmunity.shaders import step
    import opt_assets
    import shutil
    if str(unity_version.of_data(str(data)))!='2021.3.34f1':
        raise ValueError("Se requiere Unity 2021.3.34f1")
    out=work/'converted'
    job=Job(str(data),str(out),{
      'version':1,
      'textures':{'quality':'fast','mode':'search','block':[4,4],'sharp_block':[4,4],'scale':1.0,
        'keep_max':32,'min_convert':8,'mips':'drop','threads':threads,'spill_mb':96},
      'settings':{'graphics_apis':[11],'mouse_events':False},
      'quality':{'profile':'handheld','pixel_lights':0,'msaa':0,'shadow_resolution':0,'anisotropic':0,'soft_particles':False}})
    for name,fun in [('shaders',lambda:step.run(job,sources=('d3d11',),hlslcc=str(hlslcc),precision='mediump-frag')),('textures',lambda:textures.run(job)),('settings',lambda:settings.run(job)),('quality',lambda:quality.run(job)),('opt_assets',lambda:opt_assets.patch_converted_dir(out,status=status))]:
        if name=='opt_assets' and not optimize:
            continue
        status(name)
        flag=work/(name+'.ok')
        if not flag.exists():
            fun()
            flag.write_text('ok')
    for f in data.rglob('*'):
        if not f.is_file(): continue
        rel=f.relative_to(data)
        if rel.parts[0]=='Plugins' or f.suffix.lower() in ('.sav','.bak'):continue
        dst=out/rel
        if not dst.exists() or (rel.parts[0]=='Managed' and dst.stat().st_size != f.stat().st_size):
            dst.parent.mkdir(exist_ok=True,parents=True)
            tmp=dst.with_name(dst.name+'.part')
            shutil.copyfile(f,tmp)
            tmp.replace(dst)
    return out
