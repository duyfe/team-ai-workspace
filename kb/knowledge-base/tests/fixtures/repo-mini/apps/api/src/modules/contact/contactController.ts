import axios from 'axios';

export class BaseController {
  protected ok(res: any, data: unknown) { res.json({ success: true, data }); }
}

export class ContactController extends BaseController {
  async submit(req: any, res: any) {
    const ticket = await axios.post(`${process.env.ZENDESK_BASE_URL}/api/v2/tickets.json`, req.body);
    this.ok(res, ticket.data);
  }
  async submitEn(req: any, res: any) { this.ok(res, {}); }
}

export const contactController = new ContactController();
