import { Router } from 'express';
import { contactController } from './contactController';
import { verifyRecaptcha } from '@/middleware/recaptcha';

const router = Router();
router.post('/', verifyRecaptcha, contactController.submit);

const enRouter = Router();
enRouter.post('/', verifyRecaptcha, contactController.submitEn);

export { router as contactRoutes };
export { enRouter as contactEnRoutes };
