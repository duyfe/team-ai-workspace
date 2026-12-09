import { NextRequest, NextResponse } from 'next/server';

export default function middleware(request: NextRequest) {
  if (process.env.APP_ENV === 'dev' && !request.headers.get('authorization')) {
    return new NextResponse('auth required', { status: 401 });
  }
  return NextResponse.next();
}

export const config = {
  matcher: '/((?!api|trpc|_next|_vercel|.*\\..*).*)',
};
