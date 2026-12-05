import { test, expect, APIRequestContext } from '@playwright/test';

const API_BASE = 'http://localhost:8000/api/v1';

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

async function fetchLatestOtp(request: APIRequestContext, email: string): Promise<string> {
  for (let i = 0; i < 10; i += 1) {
    const res = await request.get(`${API_BASE}/auth/test-mailbox?email=${encodeURIComponent(email)}`);
    if (res.ok()) {
      const items = await res.json();
      if (items.length > 0) {
        const match = String(items[0].text_body || '').match(/\b(\d{6})\b/);
        if (match) return match[1];
      }
    }
    await new Promise((r) => setTimeout(r, 150));
  }
  throw new Error(`Timed out waiting for OTP email to ${email}`);
}

async function enterOtpDigits(page: import('@playwright/test').Page, code: string) {
  for (let i = 0; i < 6; i += 1) {
    await page.getByLabel(`Digit ${i + 1} of 6`).fill(code[i]);
  }
}

test('register (no OTP) -> 2-step OTP login with resend timer & wrong code UX -> /dashboard, then admin 300-row import & roster activation', async ({
  page,
  request,
}) => {
  await page.goto('/');
  await expect(page.getByText('Predict Placements.')).toBeVisible();

  // A. Register sends NO OTP and redirects cleanly to /login
  const uniqueEmail = `e2e.student.${Date.now()}@placeiq.edu`;
  await page.goto('/register');
  await page.getByLabel('Full Name').fill('E2E Auth Student');
  await page.getByLabel('Roll Number (Optional)').fill(`E2EREG${Date.now() % 10000}`);
  await page.getByLabel('College Email').fill(uniqueEmail);
  await page.getByLabel('Password').fill('Password@99');
  await page.getByRole('button', { name: 'Create Student Account' }).click();

  await expect(page).toHaveURL(/\/login/);

  // B. Step 1 Login -> Step 2 Enter login code -> resend disabled 60s -> wrong code UX -> valid OTP -> /dashboard
  await page.getByLabel('Email Address').fill(uniqueEmail);
  await page.getByLabel('Password').fill('Password@99');
  await page.getByRole('button', { name: 'Continue to Verification' }).click();

  await expect(page.getByText('Enter login code')).toBeVisible();
  await expect(page.getByText(/Expires in \d:\d{2}/)).toBeVisible();
  const resendBtn = page.getByRole('button', { name: /Resend code/i });
  await expect(resendBtn).toBeDisabled();

  const realLoginOtp = await fetchLatestOtp(request, uniqueEmail);
  const wrongOtp = realLoginOtp === '000000' ? '999999' : '000000';
  await enterOtpDigits(page, wrongOtp);
  await page.getByRole('button', { name: /Verify & Sign In/i }).click();
  await expect(page.getByRole('alert')).toContainText(/4 attempts remaining/i);

  await enterOtpDigits(page, realLoginOtp);
  await page.getByRole('button', { name: /Verify & Sign In/i }).click();
  await expect(page).toHaveURL(/\/dashboard/);

  // C. Sign out -> TPO Admin 2-step OTP login -> Import 300-row CSV (A:60..E:60) -> Confirm
  await page.evaluate(() => localStorage.clear());
  await page.goto('/login');
  await page.getByRole('button', { name: 'TPO Admin' }).click();
  await page.getByRole('button', { name: 'Continue to Verification' }).click();
  await expect(page.getByText('Enter login code')).toBeVisible();
  const adminOtp = await fetchLatestOtp(request, 'tpo@placeiq.edu');
  await enterOtpDigits(page, adminOtp);
  await page.getByRole('button', { name: /Verify & Sign In/i }).click();
  await expect(page).toHaveURL(/\/admin/);

  await page.goto('/admin/import');
  await expect(page.getByText('MCA FY Roster Import')).toBeVisible();
  const csvContent = buildSynthetic300Csv();
  await page.locator('input[type="file"]').setInputFiles({
    name: 'synthetic_300_roster.csv',
    mimeType: 'text/csv',
    buffer: Buffer.from(csvContent, 'utf-8'),
  });

  await page.getByRole('button', { name: 'Preview Import (Dry Run)' }).click();
  await expect(page.getByText('Dry-Run Preview Summary')).toBeVisible();
  await expect(page.getByText('New: 300')).toBeVisible();
  for (const div of ['A', 'B', 'C', 'D', 'E']) {
    const box = page.locator(`div:has(> div:text-is("Batch ${div}"))`).first();
    await expect(box.getByText('60', { exact: true })).toBeVisible();
  }

  await page.getByRole('button', { name: 'Confirm & Commit Roster' }).click();
  await expect(page.getByText('Committed Import Summary')).toBeVisible();
  await expect(page.getByText('Inserted: 300')).toBeVisible();

  await page.goto('/admin/batches');
  await expect(page.getByText('MCA FY Batch Dashboard (A–E)')).toBeVisible();
  await expect(page.getByText('Batch Comparison Table')).toBeVisible();

  // D. Activate Roll 185 (Batch D) via mock mailbox OTP -> pre-filled /student/profile + /403 guard
  await page.evaluate(() => localStorage.clear());
  await page.goto('/activate');
  await page.getByLabel('Enter Your Roll Number').fill('185');
  await page.getByRole('button', { name: 'Verify Roll Number & Batch' }).click();

  await expect(page.getByText('MCA FY — Batch D — Roll 185')).toBeVisible();
  await page.getByLabel('College / Contact Email').fill('roll185.e2e@college.edu');
  await page.getByLabel('Phone Number').fill('+919800000185');
  await page.getByRole('button', { name: 'Send OTP' }).click();

  const actOtp = await fetchLatestOtp(request, 'roll185.e2e@college.edu');
  await enterOtpDigits(page, actOtp);
  await page.getByLabel('Set Your Password').fill('Student@123');
  await page.getByRole('button', { name: 'Activate & Sign In' }).click();

  await expect(page).toHaveURL(/\/student\/profile/);
  await expect(page.getByText('MCA FY - Batch D - Roll 185')).toBeVisible();
  await expect(page.getByLabel('Display Name (Editable)')).toHaveValue('Name185 Surname185');
  const pageText = await page.locator('body').innerText();
  expect(pageText).not.toContain('Father185');
  expect(pageText).not.toContain('Mother185');

  await page.goto('/admin');
  await expect(page).toHaveURL(/\/403/);
  await expect(page.getByText('Role Restricted Area')).toBeVisible();
});
