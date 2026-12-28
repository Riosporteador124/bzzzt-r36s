#!/usr/bin/env python3
"""Build the handheld data locally from Bzzzt for Windows."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE / 'tools'
sys.path[:0] = [str(TOOLS), str(HERE)]
import cleanup_sources as cleanup
META = json.loads((TOOLS / 'inputs.json').read_bytes())
MARK = '.bzzzt-ready'
ESSENTIAL = {'bzzzt.apk', 'plugins.map', 'android_package.json', 'lib/libmono.so',
             'lib/libunity.so', 'lib/libmain.so', 'lib/libmonobdwgc-2.0.so',
             'main.1.com.portlandia.bzzzt.obb'}

def report(percent, title, detail='SELECT + START PARA CANCELAR', code=0):
    print(percent, title, detail, flush=True)
    if os.getenv('DANI_PREP_STATUS'):
        path = Path(os.environ['DANI_PREP_STATUS'])
        tmp = path.with_suffix('.tmp')
        tmp.write_text(f'{percent}\n{title}\n{detail}\n{code}\n', encoding='utf-8')
        tmp.replace(path)

def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def valid(folder, hashes):
    return all((folder / key).is_file() and digest(folder / key) == h
               for key, h in hashes.items())

def ready(root):
    game = root / 'game'
    try:
        marker = json.loads((game / MARK).read_bytes())
        files = marker['files']
        return (marker['id'] == META['id'] and ESSENTIAL.issubset(files)
                and all((game / n).is_file() and (game / n).stat().st_size == size
                        for n, size in files.items()))
    except (OSError, ValueError, KeyError, TypeError):
        return False

def find_data(original):
    copies = [f.parent for f in original.rglob('globalgamemanagers')
              if f.parent.name == 'Bzzzt_Data' and f.is_file()]
    if len(copies) != 1:
        raise ValueError('Coloca una sola carpeta Bzzzt_Data de Windows en gamedata.')
    data = copies[0]
    source = data.parent
    for name in META['required']:
        if not (data / name).is_file() or not (data / name).stat().st_size:
            raise ValueError('Falta Bzzzt_Data/' + name)
    for name, h in META['files'].items():
        if not (source / name).is_file() or digest(source / name) != h:
            raise ValueError('Falta o no coincide ' + name)
    return data

def modules(original, data, work):
    from pmunity import player, winbcl
    def installer(url):
        local = original / url.rsplit('/', 1)[-1]
        return str(local) if local.is_file() else url
    version = META['unity_version']
    official, bcl = work / 'player', work / 'bcl'
    if not valid(official, META['player']):
        report(7, 'PREPARANDO UNITY ARMV7', 'MODULO OFICIAL DE UNITY')
        player.fetch(version, str(official), installer=installer(META['url']))
        if not valid(official, META['player']):
            raise ValueError('El modulo Android de Unity no coincide con la version requerida.')
    if not valid(bcl, META['bcl']):
        report(14, 'PREPARANDO MONO', 'BIBLIOTECAS OFICIALES DE UNITY')
        winbcl.supply(str(data), str(bcl), version=version, player=str(official),
                      installer=installer(META['bcl_url']))
        if not valid(bcl, META['bcl']):
            raise ValueError('Las bibliotecas de Mono no coinciden con la version requerida.')

def managed_files(data, work):
    if os.name == 'nt':
        dotnet = TOOLS / 'windows/dotnet/dotnet.exe'
    else:
        archive = TOOLS / 'dotnet-runtime.tar.gz'
        if digest(archive) != META['dotnet']:
            raise ValueError('Runtime .NET incompleto.')
        dotnet = work / 'dotnet/dotnet'
        with tarfile.open(archive, 'r:gz') as tar:
            tar.extractall(dotnet.parent, filter='data')
        dotnet.chmod(0o755)
    dest = work / 'managed'
    dest.mkdir(exist_ok=True)
    shutil.copyfile(TOOLS / 'managed/BzzztPad.dll', dest / 'BzzztPad.dll')
    env = dict(os.environ, DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1',
               DOTNET_NOLOGO='1', DOTNET_CLI_HOME=str(work), DOTNET_CLI_TELEMETRY_OPTOUT='1')
    subprocess.run([str(dotnet), str(TOOLS / 'managed/Patch.dll'), str(data / 'Managed'),
                    str(dest)], env=env, check=True)
    names = ['Assembly-CSharp.dll', 'InControl.dll', 'BzzztPad.dll']
    return [dest / n for n in names]

def optimize_apk(apk, work):
    # R2 works on the combined Android textures, after pmunity inlines each .resS.
    import opt_assets
    prefix = 'assets/bin/Data/'
    folder = work / 'r2-assets'
    folder.mkdir(exist_ok=True)
    tmp = work / 'bzzzt-r2.tmp'
    with zipfile.ZipFile(apk) as src:
        targets = {}
        for name in (*opt_assets.TARGETS, 'globalgamemanagers'):
            if prefix + name not in src.namelist():
                continue
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with src.open(prefix + name) as reader, path.open('wb') as writer:
                shutil.copyfileobj(reader, writer, 1048576)
            targets[prefix + name] = path
        if not {'resources.assets', 'sharedassets0.assets', 'globalgamemanagers'}.issubset(
                path.name for path in targets.values()):
            raise ValueError('Faltan recursos de Bzzzt.')
        opt_assets.patch_converted_dir(folder)
        with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_STORED) as out:
            for name in src.namelist():
                stream = targets[name].open('rb') if name in targets else src.open(name)
                with stream as reader, out.open(name, 'w') as writer:
                    shutil.copyfileobj(reader, writer, 1048576)
    with zipfile.ZipFile(tmp) as check:
        if check.testzip():
            raise ValueError('Error al escribir el paquete de datos.')
        for name in ('BzzztPad.dll', 'Assembly-CSharp.dll', 'InControl.dll'):
            if not check.getinfo(prefix + 'Managed/' + name).file_size:
                raise ValueError('Falta ' + name)
    tmp.replace(apk)

def verify_and_clean(root):
    if not ready(root):
        raise ValueError('Instalacion incompleta. Se conservan los originales.')
    game = root / 'game'
    for name in ('bzzzt.apk', 'main.1.com.portlandia.bzzzt.obb'):
        with zipfile.ZipFile(game / name) as package:
            if package.testzip():
                raise ValueError('Datos incompletos. Se conservan los originales.')
    for path, expected in META['player'].items():
        if path.endswith('.so') and digest(game / 'lib' / Path(path).name) != expected:
            raise ValueError('Biblioteca de Unity incorrecta. Se conservan los originales.')
    if digest(game / 'lib/libmono.so') != digest(game / 'lib/libmonobdwgc-2.0.so'):
        raise ValueError('Mono no se copio correctamente.')
    cleanup.finish(root, verified=True)

def install(root):
    if ready(root):
        if cleanup.pending(root):
            verify_and_clean(root)
        return
    if (root / 'game').exists():
        raise ValueError('Ya existe game. Se conserva la instalacion anterior.')
    report(2, 'COMPROBANDO BZZZT PC')
    original = root / 'gamedata'
    data = find_data(original)
    from convert import convert
    from stage import stage
    from pmunity import unity_version
    if str(unity_version.of_data(str(data))) != META['unity_version']:
        raise ValueError('Se requiere Unity ' + META['unity_version'])
    work = root / ('.work-' + META['id'])
    if work.is_symlink() or work.resolve().parent != root:
        raise ValueError('Carpeta temporal no valida.')
    work.mkdir(exist_ok=True)
    if shutil.disk_usage(root).free + sum(f.stat().st_size for f in work.rglob('*') if f.is_file()) < 2 << 30:
        raise OSError('Deja al menos 2 GiB libres para preparar los datos.')
    consumed = [data.parent / name for name in META['files']]
    consumed.extend(data / name for name in META['required'])
    consumed.extend(data / name for name in (
        'boot.config', 'RuntimeInitializeOnLoads.json', 'ScriptingAssemblies.json',
        'resources.assets.resS', 'sharedassets0.assets.resS', 'Resources/unity default resources',
        'StreamingAssets/UnityServicesProjectConfiguration.json'))
    for field, location in (('url', 'player'), ('bcl_url', 'bcl')):
        if not valid(work / location, META[location]):
            consumed.append(original / META[field].rsplit('/',1)[-1])
    cleanup.store(root, cleanup.capture(root, consumed))
    modules(original, data, work)
    steps = {'shaders': (20, 'CONVIRTIENDO SHADERS GLES3'), 'textures': (40, 'TEXTURAS ASTC'),
             'settings': (60, 'AJUSTANDO GRAFICOS'), 'quality': (64, 'PERFIL PORTATIL')}
    windows = os.name == 'nt'
    hlsl = TOOLS / ('windows/pmhlslcc.exe' if windows else 'pmhlslcc')
    convert(data, work, hlsl, 4 if windows else 2, lambda n: report(*steps[n]), optimize=False)
    report(67, 'ADAPTANDO MANDO Y GUARDADO')
    patches = managed_files(data, work)
    report(74, 'CREANDO LOS DATOS LOCALES')
    output = stage(data.parent, work, patches)
    report(85, 'OPTIMIZANDO GRAFICOS R2')
    optimize_apk(output / 'bzzzt.apk', work)
    report(96, 'VERIFICANDO DATOS')
    files = {p.relative_to(output).as_posix(): p.stat().st_size
             for p in output.rglob('*') if p.is_file() and p.name != MARK}
    if not all(files.get(name, 0) > 0 for name in ESSENTIAL):
        raise ValueError('Instalacion incompleta.')
    (output / MARK).write_text(json.dumps({'id': META['id'], 'files': files}), encoding='utf8')
    output.rename(root / 'game')
    verify_and_clean(root)
    if work.resolve().parent == root and not work.is_symlink():
        shutil.rmtree(work, ignore_errors=True)

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=HERE)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if args.check:
        sys.exit(0 if ready(args.root) and not cleanup.pending(args.root) else 1)
    try:
        install(args.root.resolve())
        report(100, 'BZZZT LISTO', '', 1)
    except (Exception, SystemExit) as exc:
        report(0, 'NO SE PUDO PREPARAR', str(exc).replace('\n', ' ')[:85], -1)
        raise
