import assert from 'node:assert/strict';
import { test } from 'node:test';
import { PutObjectCommand } from '@aws-sdk/client-s3';
import { HttpResponse } from '@smithy/protocol-http';
import { createS3Client } from '../functions/utils/storage/s3Client.js';

test('custom S3 endpoints receive SigV4 path-style uploads without optional checksum framing', async () => {
    let request;
    const client = createS3Client({
        endpoint: 'https://example.s3.hf.co',
        region: 'us-east-1',
        pathStyle: true,
        accessKeyId: 'test-key',
        secretAccessKey: 'test-secret',
    }, {
        requestHandler: {
            async handle(value) {
                request = value;
                return { response: new HttpResponse({ statusCode: 200 }) };
            },
        },
    });
    try {
        await client.send(new PutObjectCommand({ Bucket: 'sample-bucket', Key: 'probe.txt', Body: new TextEncoder().encode('probe') }));
        assert.equal(request.hostname, 'example.s3.hf.co');
        assert.equal(request.path, '/sample-bucket/probe.txt');
        assert.match(request.headers.authorization, /^AWS4-HMAC-SHA256 /);
        assert.equal(request.headers['x-amz-sdk-checksum-algorithm'], undefined);
        assert.equal(request.headers['x-amz-checksum-crc32'], undefined);
        assert.equal(request.headers['content-encoding'], undefined);
        assert.equal(await client.config.requestChecksumCalculation(), 'WHEN_REQUIRED');
        assert.equal(await client.config.responseChecksumValidation(), 'WHEN_REQUIRED');
    } finally {
        client.destroy();
    }
});
