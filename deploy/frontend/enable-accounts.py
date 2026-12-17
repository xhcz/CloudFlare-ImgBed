"""Adapt the pinned upstream Vue build. Fail on changed upstream code."""
from pathlib import Path
import gzip
import hashlib
import re

root = Path(__file__).resolve().parents[2] / 'frontend-dist'
chunk = root / 'js/783.d822edba.js'
entry = root / 'js/app.29e6cfda.js'

def change(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f'Unexpected upstream bundle near {old}')
    return text.replace(old, new)

def write(path, text):
    data = text.encode('utf-8')
    path.write_bytes(data)
    with path.with_suffix(path.suffix + '.gz').open('wb') as output:
        with gzip.GzipFile(filename='', mode='wb', compresslevel=9, fileobj=output, mtime=0) as archive:
            archive.write(data)

def build(path, text):
    text = text.split('//# sourceMappingURL=')[0]
    digest = hashlib.sha256(text.encode()).hexdigest()[:8]
    write(path.with_name(path.name.split('.')[0] + '.' + digest + '.js'), text)
    return digest

def main():
    html = (root / 'index.html').read_text(encoding='utf-8')
    # Never point a newer upstream HTML/CSS release at the previous JS runtime.
    loaders = re.findall(r'src="/js/(app\.[0-9a-f]{8}\.js)"', html)
    if len(loaders) != 1 or loaders[0] not in (entry.name, 'app.9ddaf0a8.js', 'app.1462cc25.js'):
        raise ValueError('Unrecognized app loader; rebase both frontend patches first')
    text = chunk.read_text(encoding='utf-8')
    text = change(text, 'const Ge=[{value:"telegram"', 'const Ge=[{value:"auto",label:"自动分流"},{value:"telegram"')
    text = change(text, 'hasConfiguredChannels(e){const', 'hasConfiguredChannels(e){if(e==="auto")return Array.isArray(this.availableChannels.auto);const')
    text = change(text, '"all"===this.channelVisibility?Ge:', '"all"===this.channelVisibility?Ge.filter(e=>e.value!=="auto"||this.hasConfiguredChannels("auto")):')
    text = change(text, 'this.availableChannels=e.data;const', 'this.availableChannels=e.data;if(Array.isArray(e.data.auto)&&!localStorage.getItem("imgbed.manualChannel")){this.uploadChannel="auto";this.channelName=""}const')
    text = change(text, 't[12]=e=>r.uploadChannel=e', 't[12]=e=>{localStorage.setItem("imgbed.manualChannel",e);r.uploadChannel=e}')
    text = change(text, '"discord"===a){const t=9437184', '("auto"===a||"discord"===a)){const t=9437184')
    text = change(text, 'i="discord"===o?9437184', 'i=("auto"===o||"discord"===o)?9437184')
    text = change(text, 't.append("totalChunks",s.toString())', 't.append("originalFileSize",String(l)),t.append("totalChunks",s.toString())')
    chunk_hash = build(chunk, text)
    entry_hash = build(entry, change(entry.read_text(encoding='utf-8'), '783:"d822edba"', f'783:"{chunk_hash}"'))
    html = change(html, f'src="/js/{loaders[0]}"', f'src="/js/app.{entry_hash}.js"')
    if 'account/navigation.js' not in html:
        html = change(html, '</body>', '<script type="module" src="/account/navigation.js"></script></body>')
    write(root / 'index.html', html)

if __name__ == '__main__':
    main()
