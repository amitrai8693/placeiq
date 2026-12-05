import { test, expect, APIRequestContext } from '@playwright/test';

const API_BASE = 'http://localhost:8000/api/v1';
const ADMIN_EMAIL = 'e2e.admin@gmail.com';
const ADMIN_PW = 'Orbital#Shield$88';
const TPO_EMAIL = 'e2e.tpo@gmail.com';
const TPO_PW = 'Amber!Signal#99Grid';
const STUDENT_PW = 'Valkyrie$99Grid!';

function buildSynthetic300Csv(): string {
  const divisions = ['A', 'B', 'C', 'D', 'E'] as const;
  const lines = ['roll_no,name_on_sheet,batch'];
  for (let i = 1; i <= 300; i += 1) {
    const batch = divisions[Math.floor((i - 1) / 60)];
    const pad = String(i).padStart(3, '0');
    lines.push(`${i},Surname${pad} Name${pad} Father${pad} Mother${pad},${batch}`);
  }
  return lines.join('\n') + '\n';
}

async function fetchLatestMail(request: APIRequestContext, email: string, subjectFilter?: string) {
  for (let i = 0; i < 20; i += 1) {
    const res = await request.get(`${API_BASE}/auth/test-mailbox?email=${encodeURIComponent(email)}`);
    if (res.ok()) {
      const items = await res.json();
      const match = subjectFilter ? items.find((m: { subject?: string }) => m.subject === subjectFilter) : items[0];
      if (match) return match;
    }
    await new Promise((r) => setTimeout(r, 150));
  }
  throw new Error(`Timed out waiting for email to ${email} (${subjectFilter || 'any'})`);
}

async function fetchLatestOtp(request: APIRequestContext, email: string): Promise<string> {
  const mail = await fetchLatestMail(request, email, 'Your login code');
  const m = String(mail.text_body || '').match(/\b(\d{6})\b/);
  if (!m) throw new Error(`No 6-digit OTP found for ${email}`);
  return m[1];
}

async function enterOtpDigits(page: import('@playwright/test').Page, code: string) {
  for (let i = 0; i < 6; i += 1) {
    await page.getByLabel(`Digit ${i + 1} of 6`).fill(code[i]);
  }
}

test('full 3-role RBAC E2E: Admin -> Add TPO -> Accept Invite -> TPO Import 300 -> Student Register -> OTP Login -> /dashboard', async ({
  page,
  request,
}) => {
  // 1. Admin 2-step OTP login -> /admin-panel
  await page.goto('/login');
  await page.getByRole('tab', { name: 'Admin' }).click();
  await page.getByLabel('Gmail Address').fill(ADMIN_EMAIL);
  await page.getByLabel('Password', { exact: true }).fill(ADMIN_PW);
  await page.getByRole('button', { name: 'Continue to Verification' }).click();
  await expect(page.getByText('Enter login code')).toBeVisible();

  const admOtp = await fetchLatestOtp(request, ADMIN_EMAIL);
  await enterOtpDigits(page, admOtp);
  await page.getByRole('button', { name: /Verify & Sign In/i }).click();
  await expect(page).toHaveURL(/\/admin-panel/);
  await expect(page.getByText('System Admin Control Panel')).toBeVisible();

  // 2. Admin creates TPO account -> reads invite token from mock mailbox
  await page.getByRole('button', { name: 'Add TPO' }).click();
  await page.getByLabel('Full Name').fill('Meera Officer');
  await page.getByLabel('Gmail Address').last().fill(TPO_EMAIL);
  await page.getByRole('button', { name: /Create TPO & Send 24h Invite/i }).click();
  await expect(page.getByText(TPO_EMAIL)).toBeVisible();

  const inviteMail = await fetchLatestMail(request, TPO_EMAIL, 'You are invited as TPO');
  const tokMatch = String(inviteMail.text_body || '').match(/token=([A-Za-z0-9_-]+)/);
  expect(tokMatch).not.toBeNull();
  const inviteToken = tokMatch![1];

  // 3. TPO opens invite link & sets own password -> redirects to /login
  await page.evaluate(() => localStorage.clear());
  await page.goto(`/accept-invite?token=${inviteToken}`);
  await expect(page.getByText('Accept TPO Invitation')).toBeVisible();
  await page.locator('#policy-password-input').fill(TPO_PW);
  await page.locator('#policy-confirm-password-input').fill(TPO_PW);
  await page.getByRole('button', { name: 'Activate Account' }).click();
  await expect(page).toHaveURL(/\/login/);

  // 4. TPO logs in via TPO tab + OTP -> lands on /tpo -> cannot visit /admin-panel (403)
  await page.getByRole('tab', { name: 'TPO' }).click();
  await page.getByLabel('Gmail Address').fill(TPO_EMAIL);
  await page.getByLabel('Password', { exact: true }).fill(TPO_PW);
  await page.getByRole('button', { name: 'Continue to Verification' }).click();
  await expect(page.getByText('Enter login code')).toBeVisible();
  const tpoOtp = await fetchLatestOtp(request, TPO_EMAIL);
  await enterOtpDigits(page, tpoOtp);
  await page.getByRole('button', { name: /Verify & Sign In/i }).click();
  await expect(page).toHaveURL(/\/tpo/);

  await page.goto('/admin-panel');
  await expect(page).toHaveURL(/\/403/);

  // 5. TPO imports 300-row roster CSV -> preview A:60..E:60 -> Confirm
  await page.goto('/tpo/import');
  await page.locator('input[type="file"]').setInputFiles({
    name: 'synthetic_300_roster.csv',
    mimeType: 'text/csv',
    buffer: Buffer.from(buildSynthetic300Csv(), 'utf-8'),
  });
  await page.getByRole('button', { name: 'Preview Import (Dry Run)' }).click();
  await expect(page.getByText('Dry-Run Preview Summary')).toBeVisible();
  for (const div of ['A', 'B', 'C', 'D', 'E']) {
    const box = page.locator(`div:has(> div:text-is("Batch ${div}"))`).first();
    await expect(box.getByText('60', { exact: true })).toBeVisible();
  }
  await page.getByRole('button', { name: 'Confirm & Commit Roster' }).click();
  await expect(page.getByText('Inserted: 300')).toBeVisible();

  await page.goto('/tpo/batches');
  await expect(page.getByText('Batch Comparison Table')).toBeVisible();

  // 6. Student registers on /register for Roll 185 Batch D -> redirects to /login (NO OTP)
  await page.evaluate(() => localStorage.clear());
  await page.goto('/register');
  await page.getByLabel('Full Name').fill('Name185 Surname185');
  await page.getByLabel('Roll No').fill('185');
  await page.getByLabel('Batch').selectOption('D');
  await page.getByLabel('Gmail Address').fill('s185.e2e@gmail.com');
  await page.locator('#policy-password-input').fill(STUDENT_PW);
  await page.locator('#policy-confirm-password-input').fill(STUDENT_PW);
  await page.getByRole('button', { name: /Claim Account/i }).click();
  await expect(page).toHaveURL(/\/login/);

  // 7. Student logs in on Student tab -> 60s resend disabled + wrong code UX -> valid OTP -> /dashboard
  await page.getByRole('tab', { name: 'Student' }).click();
  await page.getByLabel('Gmail Address').fill('s185.e2e@gmail.com');
  await page.getByLabel('Password', { exact: true }).fill(STUDENT_PW);
  await page.getByRole('button', { name: 'Continue to Verification' }).click();
  await expect(page.getByText('Enter login code')).toBeVisible();
  await expect(page.getByRole('button', { name: /Resend code/i })).toBeDisabled();

  const stuOtp = await fetchLatestOtp(request, 's185.e2e@gmail.com');
  const wrongOtp = stuOtp === '000000' ? '999999' : '000000';
  await enterOtpDigits(page, wrongOtp);
  await page.getByRole('button', { name: /Verify & Sign In/i }).click();
  await expect(page.getByRole('alert')).toContainText(/4 attempts remaining/i);

  await enterOtpDigits(page, stuOtp);
  await page.getByRole('button', { name: /Verify & Sign In/i }).click();
  await expect(page).toHaveURL(/\/dashboard/);

  // 8. Check pre-filled Student profile & 403 cross-role guard
  await page.goto('/student/profile');
  await expect(page.getByText('MCA FY - Batch D - Roll 185')).toBeVisible();
  await expect(page.getByLabel('Display Name (Editable)')).toHaveValue('Name185 Surname185');

  await page.goto('/tpo');
  await expect(page).toHaveURL(/\/403/);
  await page.goto('/admin-panel');
  await expect(page).toHaveURL(/\/403/);
});
