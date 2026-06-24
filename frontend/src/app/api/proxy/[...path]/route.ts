import { NextRequest, NextResponse } from 'next/server';

const BACKEND_URL = process.env.BACKEND_URL || 'http://localhost:5000';

function backendUrl(pathArray: string[], request: NextRequest) {
  const path = pathArray.join('/');
  return `${BACKEND_URL}/api/${path}${request.nextUrl.search}`;
}

function forwardedHeaders(request: NextRequest, fallbackContentType = 'application/json') {
  const headers: Record<string, string> = {
    'Authorization': request.headers.get('Authorization') || '',
  };
  const contentType = request.headers.get('Content-Type') || fallbackContentType;
  if (contentType) headers['Content-Type'] = contentType;
  return headers;
}

export async function GET(
  request: NextRequest,
  { params }: { params: Promise<{ path: string[] }> }
) {
  const { path: pathArray } = await params;
  const url = backendUrl(pathArray, request);

  try {
    const response = await fetch(url, {
      headers: {
        'Authorization': request.headers.get('Authorization') || '',
        'Content-Type': 'application/json',
      },
    });

    const data = await response.json();
    return NextResponse.json(data, { status: response.status });
  } catch {
    return NextResponse.json(
      { error: 'Backend service unavailable' },
      { status: 503 }
    );
  }
}

export async function POST(
  request: NextRequest,
  { params }: { params: Promise<{ path: string[] }> }
) {
  const { path: pathArray } = await params;
  const url = backendUrl(pathArray, request);

  try {
    const body = await request.arrayBuffer();
    const response = await fetch(url, {
      method: 'POST',
      headers: forwardedHeaders(request),
      body,
    });

    const data = await response.json();
    return NextResponse.json(data, { status: response.status });
  } catch {
    return NextResponse.json(
      { error: 'Backend service unavailable' },
      { status: 503 }
    );
  }
}

export async function PUT(
  request: NextRequest,
  { params }: { params: Promise<{ path: string[] }> }
) {
  const { path: pathArray } = await params;
  const url = backendUrl(pathArray, request);

  try {
    const body = await request.text();
    const response = await fetch(url, {
      method: 'PUT',
      headers: forwardedHeaders(request),
      body,
    });

    const data = await response.json();
    return NextResponse.json(data, { status: response.status });
  } catch {
    return NextResponse.json(
      { error: 'Backend service unavailable' },
      { status: 503 }
    );
  }
}

export async function DELETE(
  request: NextRequest,
  { params }: { params: Promise<{ path: string[] }> }
) {
  const { path: pathArray } = await params;
  const url = backendUrl(pathArray, request);

  try {
    const response = await fetch(url, {
      method: 'DELETE',
      headers: {
        'Authorization': request.headers.get('Authorization') || '',
        'Content-Type': 'application/json',
      },
    });

    const data = await response.json();
    return NextResponse.json(data, { status: response.status });
  } catch {
    return NextResponse.json(
      { error: 'Backend service unavailable' },
      { status: 503 }
    );
  }
}
