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
    path.write_text(text)
    path.with_suffix(path.suffix + '.gz').write_bytes(gzip.compress(text.encode(), mtime=0))

edits = {
    '604.5b7069c2': [
        ('src:i.fileLink,"preview-src-list":[i.fileLink]', 'src:imgbedPreview(i.fileLink,"screen"),"preview-src-list":[imgbedPreview(i.fileLink,"screen")]', 1),
        ('src:i.fileLink,"preview-src-list":i.previewSrcList', 'src:imgbedPreview(i.fileLink),"preview-src-list":i.previewSrcList.map(e=>imgbedPreview(e,"screen"))', 1),
        ('src:i.fileLink,class:"list-preview-img",loading:"lazy"', 'src:imgbedPreview(i.fileLink),class:"list-preview-img",loading:"lazy"', 1),
    ],
    '657.6c34e6db': [
        ('src:l.getFileUrl(i.name),alt:i.name,loading:"lazy"', 'src:imgbedPreview(l.getFileUrl(i.name)),alt:i.name,loading:"lazy"', 1),
        ('src:l.getFileUrl(l.currentPreviewFile.name),class:"preview-image"', 'src:imgbedPreview(l.getFileUrl(l.currentPreviewFile.name),"screen"),class:"preview-image"', 1),
        ('src:l.getFileUrl(e.name),"is-image":l.isImage(e)', 'src:l.isImage(e)?imgbedPreview(l.getFileUrl(e.name),"screen"):l.getFileUrl(e.name),"is-image":l.isImage(e)', 1),
        ('handleImageError(e){const t=e.target,i=parseInt(t.dataset.retryCount||"0"),s=3;if(i<s){t.dataset.retryCount=i+1;const e=t.src.split("?_retry=")[0];setTimeout(()=>{t.src=e+"?_retry="+Date.now()},500*(i+1))}else t.style.display="none"}',
         'handleImageError(e){e.target.style.visibility="hidden"}', 1),
    ],
    '375.e18b9f7f': [
        ('src:e.url,loading:"lazy"', 'src:imgbedPreview(e.url),loading:"lazy"', 2),
    ],
}

entry_path = root / 'js' / 'app.f207ee7c.js'
entry = entry_path.read_text()
for chunk, rules in edits.items():
    path = root / 'js' / f'{chunk}.js'
    code = path.read_text()
    for old, new, count in rules:
        code = replace(code, old, new, count)
    code = code.split('//# sourceMappingURL=')[0]
    digest = hashed_asset(path, f'(()=>{{{helper}{code}}})();')
    chunk_id, prior = chunk.split('.')
    entry = replace(entry, f'{chunk_id}:"{prior}"', f'{chunk_id}:"{digest}"')

entry_hash = hashed_asset(entry_path, entry)
index = root / 'index.html'
html, changes = re.subn(r'app\.[0-9a-f]{8}\.js', f'app.{entry_hash}.js', index.read_text())
assert changes == 1, 'Unexpected app script count'
write(index, html)
