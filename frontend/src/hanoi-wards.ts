export type HanoiWard = {
  code: string;
  name: string;
};

// Danh sách 14 phường tiêu biểu của TP. Hà Nội sau sắp xếp đơn vị hành chính 2025 (Nghị quyết 1656/NQ-UBTVQH15).
export const HANOI_WARDS: HanoiWard[] = [
  { code: 'hoan-kiem', name: 'Phường Hoàn Kiếm' },
  { code: 'cua-nam', name: 'Phường Cửa Nam' },
  { code: 'ba-dinh', name: 'Phường Ba Đình' },
  { code: 'ngoc-ha', name: 'Phường Ngọc Hà' },
  { code: 'giang-vo', name: 'Phường Giảng Võ' },
  { code: 'dong-da', name: 'Phường Đống Đa' },
  { code: 'kim-lien', name: 'Phường Kim Liên' },
  { code: 'van-mieu-quoc-tu-giam', name: 'Phường Văn Miếu - Quốc Tử Giám' },
  { code: 'lang', name: 'Phường Láng' },
  { code: 'hai-ba-trung', name: 'Phường Hai Bà Trưng' },
  { code: 'bach-mai', name: 'Phường Bạch Mai' },
  { code: 'thanh-xuan', name: 'Phường Thanh Xuân' },
  { code: 'cau-giay', name: 'Phường Cầu Giấy' },
  { code: 'yen-hoa', name: 'Phường Yên Hòa' },
];

export type AddressParts = {
  wardCode: string;
  street: string;
  alley: string;
  note: string;
};

export function formatDeliveryAddress({ wardCode, street, alley, note }: AddressParts): string {
  const ward = HANOI_WARDS.find((w) => w.code === wardCode);
  const cleanStreet = street.trim();
  if (!ward || !cleanStreet) return '';
  const cleanAlley = alley.trim();
  const alleyPart = cleanAlley
    ? /^(ngõ|ngách)\b/i.test(cleanAlley)
      ? cleanAlley
      : `Ngõ ${cleanAlley}`
    : '';
  const base = [cleanStreet, alleyPart, ward.name, 'Hà Nội'].filter(Boolean).join(', ');
  const cleanNote = note.trim();
  return cleanNote ? `${base} (Ghi chú: ${cleanNote})` : base;
}

export function parseDeliveryAddress(raw: string): AddressParts {
  const text = (raw || '').trim();
  if (!text) return { wardCode: '', street: '', alley: '', note: '' };
  let body = text;
  let note = '';
  const noteMatch = body.match(/\s*\(Ghi chú:\s*([^)]*)\)\s*$/);
  if (noteMatch) {
    note = noteMatch[1].trim();
    body = body.slice(0, noteMatch.index).trim();
  }
  const parts = body.split(',').map((p) => p.trim()).filter(Boolean);
  if (parts.length && /^Hà Nội$/i.test(parts[parts.length - 1])) {
    parts.pop();
  }
  let wardCode = '';
  if (parts.length) {
    const matched = HANOI_WARDS.find((w) => w.name.toLowerCase() === parts[parts.length - 1].toLowerCase());
    if (matched) {
      wardCode = matched.code;
      parts.pop();
    }
  }
  let alley = '';
  if (parts.length >= 2 && /^(ngõ|ngách)\b/i.test(parts[parts.length - 1])) {
    alley = parts.pop()!;
  }
  return { wardCode, street: parts.join(', '), alley, note };
}
