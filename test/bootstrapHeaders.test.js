import assert from 'node:assert/strict';
import { onRequest } from '../functions/_middleware.js';

const configured = {
    IMGBED_REQUIRE_CONFIGURED_AUTH: 'true',
    BASIC_USER: 'test-user',
    BASIC_PASS: 'test-password',
    AUTH_CODE: 'test-code',
};

function assertHeaders(response) {
    assert.equal(response.headers.get('X-Project'), 'CloudFlare-ImgBed');
    assert.equal(response.headers.get('X-Powered-By'), 'SanyueQi');
}

describe('bootstrap guard and project response headers', () => {
    for (const name of ['BASIC_USER', 'BASIC_PASS', 'AUTH_CODE']) {
        it('short-circuits with an uncacheable marked response when ' + name + ' is incomplete', async () => {
            for (const invalid of [undefined, '', '  ', null, 123]) {
                const env = { ...configured, [name]: invalid };
                const response = await onRequest({
                    env,
                    data: { serverRuntime: 'worker' },
                    next: () => assert.fail('unconfigured instance must not invoke its handler'),
                });
                assert.equal(env.SERVER_RUNTIME, 'worker');
                assert.equal(response.status, 503);
                assert.equal(response.headers.get('Cache-Control'), 'no-store');
                assert.equal(response.headers.get('Content-Type'), 'text/plain; charset=utf-8');
                assert.equal(await response.text(), 'ImgBed configuration incomplete');
                assertHeaders(response);
            }
        });
    }

    it('awaits the next handler exactly once on configured or opt-out instances', async () => {
        for (const env of [{ ...configured }, {}, { IMGBED_REQUIRE_CONFIGURED_AUTH: 'false' }]) {
            const original = new Response('ok', {
                status: 201,
                headers: { 'Cache-Control': 'private', 'X-Project': 'source' },
            });
            let calls = 0;
            const response = await onRequest({
                env,
                data: {},
                next: async () => { calls++; return original; },
            });
            assert.equal(calls, 1);
            assert.equal(env.SERVER_RUNTIME, 'pages');
            assert.equal(response.status, 201);
            assert.equal(response.headers.get('Cache-Control'), 'private');
            assert.equal(response.body, original.body);
            assert.equal(await response.text(), 'ok');
            assertHeaders(response);
        }
    });
});
