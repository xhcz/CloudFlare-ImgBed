"""Apply bounded preview URLs to the pinned Vue build without changing original links."""
from pathlib import Path
import gzip
import hashlib
import re

root = Path(__file__).resolve().parents[2] / 'frontend-dist'
helper = '''function imgbedPreview(value,size="thumb"){try{const url=new URL(value,location.origin);if(url.origin!==location.origin||!url.pathname.startsWith("/file/"))return "";url.searchParams.delete("fallback");url.searchParams.set("imgbed-preview",size);return url.href}catch{return ""}}'''

def replace(text, old, new, count=1):
    if text.count(old) != count:
        raise ValueError(f'Unexpected upstream preview markup near {old}')
    return text.replace(old, new)

def hashed_asset(path, text):
    text = text.split('//# sourceMappingURL=')[0]
    digest = hashlib.sha256(text.encode()).hexdigest()[:8]
    name = f'{path.name.split(".")[0]}.{digest}.js'
    write(path.with_name(name), text)
    return digest

def write(path, text):
    data = text.encode('utf-8')
    path.write_bytes(data)
    with path.with_suffix(path.suffix + '.gz').open('wb') as output:
        with gzip.GzipFile(filename='', mode='wb', compresslevel=9, fileobj=output, mtime=0) as archive:
            archive.write(data)

edits = {
    '183.5e2ec136': [
        ('src:a.fileLink,"preview-src-list":[a.fileLink]', 'src:imgbedPreview(a.fileLink,"screen"),"preview-src-list":[imgbedPreview(a.fileLink,"screen")]', 1),
        ('src:a.fileLink,"preview-src-list":a.previewSrcList', 'src:imgbedPreview(a.fileLink),"preview-src-list":a.previewSrcList.map(e=>imgbedPreview(e,"screen"))', 1),
        ('src:a.fileLink,class:"list-preview-img",loading:"lazy"', 'src:imgbedPreview(a.fileLink),class:"list-preview-img",loading:"lazy"', 1),
    ],
    '38.5d302524': [
        ('src:l.getFileUrl(i.name),alt:i.name,loading:"lazy"', 'src:imgbedPreview(l.getFileUrl(i.name)),alt:i.name,loading:"lazy"', 1),
        ('src:l.getFileUrl(l.currentPreviewFile.name),class:"preview-image"', 'src:imgbedPreview(l.getFileUrl(l.currentPreviewFile.name),"screen"),class:"preview-image"', 1),
        ('src:l.getFileUrl(e.name),"is-image":l.isImage(e)', 'src:l.isImage(e)?imgbedPreview(l.getFileUrl(e.name),"screen"):l.getFileUrl(e.name),"is-image":l.isImage(e)', 1),
        ('handleImageError(e){const t=e.target,i=parseInt(t.dataset.retryCount||"0"),s=3;if(i<s){t.dataset.retryCount=i+1;const e=t.src.split("?_retry=")[0];setTimeout(()=>{t.src=e+"?_retry="+Date.now()},500*(i+1))}else t.style.display="none"}',
         'handleImageError(e){e.target.style.visibility="hidden"}', 1),
    ],
    '783.1ef8b3d4': [
        ('src:e.url,loading:"lazy"', 'src:imgbedPreview(e.url),loading:"lazy"', 2),
    ],
}

entry_path = root / 'js' / 'app.9ddaf0a8.js'
entry = entry_path.read_text(encoding='utf-8')
for chunk, rules in edits.items():
    path = root / 'js' / f'{chunk}.js'
    code = path.read_text(encoding='utf-8')
    for old, new, count in rules:
        code = replace(code, old, new, count)
    code = code.split('//# sourceMappingURL=')[0]
    digest = hashed_asset(path, f'(()=>{{{helper}{code}}})();')
    chunk_id, prior = chunk.split('.')
    entry = replace(entry, f'{chunk_id}:"{prior}"', f'{chunk_id}:"{digest}"')

entry_hash = hashed_asset(entry_path, entry)
index = root / 'index.html'
html = index.read_text(encoding='utf-8')
loaders = re.findall(r'src="/js/(app\.[0-9a-f]{8}\.js)"', html)
if (len(loaders) != 1 or loaders[0] not in (entry_path.name, f'app.{entry_hash}.js')
        or html.count('src="/account/navigation.js"') != 1):
    raise ValueError('Run enable-accounts.py on this upstream release first')
write(index, replace(html, f'src="/js/{loaders[0]}"', f'src="/js/app.{entry_hash}.js"'))
