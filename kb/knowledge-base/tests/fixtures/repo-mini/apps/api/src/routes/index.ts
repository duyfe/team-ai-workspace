import { Router, Request, Response } from 'express';
import { contactRoutes, contactEnRoutes } from '@/modules/contact/contactRoutes';

const router = Router();

router.get('/api/health', (_req: Request, res: Response) => {
  res.json({ ok: true });
});

router.use('/api/jp/contact', contactRoutes);
router.use('/api/en/contact', contactEnRoutes);

export { router as appRoutes };
