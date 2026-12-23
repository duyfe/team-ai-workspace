export async function verifyRecaptcha(req: any, res: any, next: any) {
  if (process.env.IS_LOCAL) return next();
  const secret = process.env.RECAPTCHA_SECRET_KEY;
  if (!secret) return next();
  next();
}
