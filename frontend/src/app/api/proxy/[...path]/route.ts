import { NextRequest, NextResponse } from 'next/server';

// Render's free tier can take 30-60s to wake; give the backend room to answer.
export const maxDuration = 60;

const BACKEND_URL = process.env.BACKEND_URL || 'http://localhost:5000';
const UPSTREAM_TIMEOUT_MS = 55_000;

type RouteContext = { params: Promise<{ path: string[] }> };

function backendUrl(pathArray: string[], request: NextRequest) {
  const path = pathArray.map(encodeURIComponent).join('/');
  return `${BACKEND_URL}/api/${path}${request.nextUrl.search}`;
}

function forwardedHeaders(request: NextRequest, hasBody: boolean) {
  const headers: Record<string, string> = {
    Authorization: request.headers.get('Authorization') || '',
  };
  const key = request.headers.get('X-API-Key');
  if (key) headers['X-API-Key'] = key;
  const contentType = request.headers.get('Content-Type');
  if (hasBody) {
    // Keep the caller's type so multipart boundaries survive the hop.
    headers['Content-Type'] = contentType || 'application/json';
  }
  return headers;
}

async function toClientResponse(upstream: Response) {
  if (upstream.status === 204 || upstream.status === 304) {
    return new NextResponse(null, { status: upstream.status });
  }
  const contentType = upstream.headers.get('Content-Type') || '';
  if (contentType.includes('application/json')) {
    try {
      return NextResponse.json(await upstream.json(), { status: upstream.status });
    } catch {
      // Fall through: a JSON content type with an unparseable body.
    }
  }
  // Pass non-JSON bodies (Render's HTML error pages, files) through as-is.
  const body = await upstream.arrayBuffer();
  return new NextResponse(body, {
    status: upstream.status,
    headers: contentType ? { 'Content-Type': contentType } : undefined,
  });
}

async function forward(method: string, request: NextRequest, context: RouteContext) {
  const { path: pathArray } = await context.params;
  const url = backendUrl(pathArray, request);
  const hasBody = method !== 'GET' && method !== 'HEAD';
  const body = hasBody ? await request.arrayBuffer() : undefined;

  try {
    const upstream = await fetch(url, {
      method,
      headers: forwardedHeaders(request, hasBody && !!body && body.byteLength > 0),
      body: body && body.byteLength > 0 ? body : undefined,
      signal: AbortSignal.timeout(UPSTREAM_TIMEOUT_MS),
      cache: 'no-store',
    });
    return await toClientResponse(upstream);
  } catch (error) {
    const timedOut = error instanceof Error && (error.name === 'TimeoutError' || error.name === 'AbortError');
    return NextResponse.json(
      { error: timedOut ? 'Backend timed out' : 'Backend service unavailable' },
      { status: timedOut ? 504 : 503 }
    );
  }
}

export function GET(request: NextRequest, context: RouteContext) {
  return forward('GET', request, context);
}

export function POST(request: NextRequest, context: RouteContext) {
  return forward('POST', request, context);
}

export function PUT(request: NextRequest, context: RouteContext) {
  return forward('PUT', request, context);
}

export function PATCH(request: NextRequest, context: RouteContext) {
  return forward('PATCH', request, context);
}

export function DELETE(request: NextRequest, context: RouteContext) {
  return forward('DELETE', request, context);
}
