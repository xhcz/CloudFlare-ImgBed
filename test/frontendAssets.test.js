import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import { Script, runInNewContext } from 'node:vm';
import { gunzipSync } from 'node:zlib';

// Follow the actual entry points (not just any old generated files in js/).
const read = name => readFileSync('frontend-dist/' + name, 'utf8');

function checked(name) {
    const code = read(name);
    assert.equal(gunzipSync(readFileSync('frontend-dist/' + name + '.gz')).toString(), code, name);
    if (name.endsWith('.js')) {
        assert.equal(createHash('sha256').update(code).digest('hex').slice(0, 8), name.split('.')[1], name);
        new Script(code, { filename: name }); // Check syntax without running the Vue app.
    }
    return code;
}

function between(code, start, end) {
    const begin = code.indexOf(start);
    const stop = code.indexOf(end, begin + start.length);
    assert.ok(begin >= 0 && stop >= 0, 'Expected bundle fragment ' + start);
    return code.slice(begin, stop);
}

describe('Pinned frontend customizations', function () {
    let html, hashes, upload, list, gallery;

    before(() => {
        html = checked('index.html');
        const scripts = [...html.matchAll(/src="\/(js\/app\.[a-f0-9]{8}\.js)"/g)];
        assert.equal(scripts.length, 1);
        const loader = checked(scripts[0][1]);
        const table = between(loader, 'return"js/"+e+"."+{', '}[e]+".js"');
        hashes = new Map([...table.matchAll(/(\d+):"([a-f0-9]{8})"/g)].map(m => [+m[1], m[2]]));
        [upload, list, gallery] = [783, 183, 38].map(id => checked(`js/${id}.${hashes.get(id)}.js`));
    });

    it('keeps the upstream loader, account navigation and all lazy chunks in sync', () => {
        assert.match(html, /window\.__siteEntryBootstrap/);
        assert.match(html, /src="\/entry\/entry-loader\.[\da-f]+\.js"/);
        assert.equal(html.split('src="/account/navigation.js"').length, 2);
        for (const [, path] of html.matchAll(/(?:src|href)="(\/[^"]+)"/g)) {
            assert.ok(existsSync('frontend-dist' + path), path);
        }
        for (const [id, hash] of hashes) {
            assert.ok(existsSync(`frontend-dist/js/${id}.${hash}.js`), String(id));
        }
    });

    it('only offers automatic routing for an advertised auto channel, including an empty list', () => {
        const channels = between(upload, 'const Ge=[{value:', ';var');
        const has = between(upload, 'hasConfiguredChannels(e){', ',handleChannelVisibilityChange');
        const options = between(upload, 'visibleChannelOptions(){', ',dialogWidth()');
        const methods = runInNewContext(channels + ';({' + has + ',' + options + '})');
        for (const channelVisibility of ['all', 'configured']) {
            for (const auto of [undefined, [], null]) {
                const availableChannels = { auto, s3: [{ name: 'test' }] };
                const values = methods.visibleChannelOptions.call({ ...methods, channelVisibility, availableChannels });
                assert.equal(values.some(option => option.value === 'auto'), Array.isArray(auto));
                assert.ok(values.some(option => option.value === 's3'));
            }
        }
        const select = between(upload, 'this.availableChannels=e.data;', 'const t=this.storeChannelName');
        for (const saved of [null, 's3']) {
            const settings = { e: { data: { auto: [] } }, localStorage: { getItem: () => saved },
                uploadChannel: 's3', channelName: 'test' };
            runInNewContext(select, settings);
            assert.equal(settings.uploadChannel, saved || 'auto');
            assert.equal(settings.channelName, saved ? 'test' : '');
        }
        assert.ok(upload.includes('localStorage.setItem("imgbed.manualChannel",e)'));
    });

    it('uses the 9 MiB auto and Discord threshold; preserves other dispatch and byte metadata', () => {
        const method = between(upload, 'uploadFile(e){', ',processUploadQueue(');
        const dispatch = runInNewContext('({' + method + '})');
        const limit = 9 * 1024 * 1024;
        for (const channel of ['auto', 'discord', 's3', 'huggingface']) {
            for (const size of [limit, limit + 1, 21 * 1024 * 1024]) {
                const calls = [];
                dispatch.uploadFile.call({
                    fileList: [{ uid: 'fixture' }], activeUploads: 0, maxConcurrentUploads: 1,
                    uploadChannel: channel, uploadSingleFile: () => calls.push('single'),
                    uploadToHuggingFaceDirect: () => calls.push('direct'), uploadFileInChunks: () => calls.push('chunks')
                }, { file: { uid: 'fixture', size } });
                const small = ['auto', 'discord'].includes(channel);
                const large = size > (small ? limit : 20 * 1024 * 1024);
                assert.deepEqual(calls, [large ? channel === 'huggingface' ? 'direct' : 'chunks' : 'single']);
            }
        }
        const size = between(upload, 'const i=("auto"===o', ',r=t.serverCompress');
        const form = between(upload, 'const t=new FormData;t.append("originalFileName"', ';const m=await');
        const payload = runInNewContext(size + ';' + form + ';t', {
            e: { file: { size: limit + 1, name: 'photo.jpg', type: 'image/jpeg' } }, o: 'auto', FormData
        });
        assert.equal(payload.get('totalChunks'), '2');
        assert.equal(payload.get('originalFileSize'), String(limit + 1));
    });

    it('bounds image previews, drops original fallback and retains explicit opens/downloads', () => {
        for (const chunk of [upload, list, gallery]) {
            const helper = between(chunk, 'function imgbedPreview(', '}}') + '}}';
            const preview = runInNewContext(helper + ';imgbedPreview', { URL, location: { origin: 'https://test.invalid' } });
            const path = '/file/a.gif?from=admin&fallback=original';
            assert.equal(preview(path), 'https://test.invalid/file/a.gif?from=admin&imgbed-preview=thumb');
            assert.equal(preview(path, 'screen'), 'https://test.invalid/file/a.gif?from=admin&imgbed-preview=screen');
            assert.equal(preview('https://external.invalid/file/a.jpg'), '');
            assert.equal(preview('/other'), '');
        }
        assert.equal(upload.split('src:imgbedPreview(e.url),loading:"lazy"').length, 3);
        assert.ok(list.includes('src:imgbedPreview(a.fileLink),class:"list-preview-img"'));
        assert.ok(list.includes('a.previewSrcList.map(e=>imgbedPreview(e,"screen"))'));
        assert.ok(list.includes('src:imgbedPreview(a.fileLink,"screen")'));
        assert.ok(list.includes('window.open(this.fileLink,"_blank")'));
        assert.ok(gallery.includes('src:imgbedPreview(l.getFileUrl(i.name))'));
        assert.ok(gallery.includes('src:imgbedPreview(l.getFileUrl(l.currentPreviewFile.name),"screen")'));
        assert.ok(gallery.includes('src:l.isImage(e)?imgbedPreview(l.getFileUrl(e.name),"screen"):l.getFileUrl(e.name)'));
        assert.ok(gallery.includes('handleImageError(e){e.target.style.visibility="hidden"}'));
        assert.ok(gallery.includes('t.href=this.getFileUrl(e),t.download='));
    });
});
