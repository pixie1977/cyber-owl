# -*- coding: utf-8 -*-
"""
Skeleton: обучение модели распознавания времени в свободной русской фразе
Абсолютные выражения + относительные 'через ...'
PyTorch ≥1.13
$ pip install torch tqdm
"""
import itertools
import json
import random
import re
from collections import Counter

import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader

from logic.UserAlarmDetectorVector import detect_intent, extract_message, equ, NUM_WORDS, CONTEXT_TIME_DELTA_MINUTES, \
    CONTEXT_TIME_DELTA_HOURS, CONTEXT_TIME_HALF_HOURS
from logic.basic.Constants import TIME_PARSER_MODEL_FNAME, TIME_PARSER_STOI_FNAME
from utils.TimeToWords import plural

SEED = 42
random.seed(SEED)
torch.manual_seed(SEED)

# ─────────────────────────────────────────
# 1. СЛОВАРЬ ЧИСЛОВЫХ СЛОВ
# ─────────────────────────────────────────
ONES = ["ноль", "один", "два", "три", "четыре", "пять", "шесть", "семь",
        "восемь", "девять", "десять", "одиннадцать", "двенадцать",
        "тринадцать", "четырнадцать", "пятнадцать", "шестнадцать",
        "семнадцать", "восемнадцать", "девятнадцать"]
TENS = ["двадцать", "тридцать", "сорок", "пятьдесят"]
PAIR_WORDS = {"пару": 2, "пара": 2}


def num2words(n: int) -> str:
    if n < 20: return ONES[n]
    t, u = divmod(n, 10)
    res = TENS[t - 2]
    if u: res += f" {ONES[u]}"
    return res


# ─────────────────────────────────────────
# 2. ГЕНЕРАТОР ФРАЗ
# ─────────────────────────────────────────
def phrase_absolute(h: int, m: int) -> str:
    """Базовый вариант 'hh mm'."""
    return f"{num2words(h)} {num2words(m)}"


def word_in(word: str, text: str) -> bool:
    words = re.findall(r'[а-яё0-9]+', text.lower())
    for w in words:
        if equ(w, word):
            return True
    return False


def build_dataset(N: int = 100):
    pairs = []
    for _ in range(N):

        pairs.append(("полдень", (0, 12, 0)))
        pairs.append(("полночь", (0, 0, 0)))
        pairs.append(("час ровно", (0, 1, 0)))

        for key in NUM_WORDS:
            val_hour = NUM_WORDS[key]

            if val_hour > 23:
                continue

            new_context_key: str = ' '.join([num2words(val_hour), 'ровно'])
            pairs.append((new_context_key, (0, val_hour, 0)))

            new_context_key: str = ' '.join([num2words(val_hour), 'ноль-ноль'])
            pairs.append((new_context_key, (0, val_hour, 0)))

            new_context_key: str = ' '.join([num2words(val_hour), 'ноль ноль'])
            pairs.append((new_context_key, (0, val_hour, 0)))

            new_context_key: str = ' '.join([num2words(val_hour), plural('час', val_hour, with_charges=False), 'ровно'])
            pairs.append((new_context_key, (0, val_hour, 0)))

            for minutes in range(9):
                new_context_key = ' '.join(
                    [num2words(val_hour), plural('час', val_hour, with_charges=False), 'ноль',
                     num2words(minutes)])
                pairs.append((new_context_key, (0, val_hour, minutes)))
                new_context_key = ' '.join([num2words(val_hour), 'ноль', num2words(minutes)])
                pairs.append((new_context_key, (0, val_hour, minutes)))

            for minutes in range(59):
                new_context_key = ' '.join(
                    [num2words(val_hour), plural('час', val_hour, with_charges=False),
                     num2words(minutes)])
                pairs.append((new_context_key, (0, val_hour, minutes)))
                new_context_key = ' '.join([num2words(val_hour), num2words(minutes)])
                pairs.append((new_context_key, (0, val_hour, minutes)))

            new_context_key = ' '.join(['без одной минуты', num2words(val_hour)])
            pre_val = val_hour - 1
            if pre_val < 0:
                pre_val = 23
            pairs.append((new_context_key, (0, pre_val, 59)))

            new_context_key = ' '.join(['без минуты', num2words(val_hour)])
            pre_val = val_hour - 1
            if pre_val < 0:
                pre_val = 23
            pairs.append((new_context_key, (0, pre_val, 59)))

            new_context_key = ' '.join(['без минутки', num2words(val_hour)])
            pre_val = val_hour - 1
            if pre_val < 0:
                pre_val = 23
            pairs.append((new_context_key, (0, pre_val, 59)))

            for _ in range(10):
                new_context_key = ' '.join(['без четверти', num2words(val_hour)])
                pre_val = val_hour - 1
                if pre_val < 0:
                    pre_val = 23
                pairs.append((new_context_key, (0, pre_val, 45)))

                new_context_key = ' '.join(['без пятнадцати', num2words(val_hour)])
                pre_val = val_hour - 1
                if pre_val < 0:
                    pre_val = 23
                pairs.append((new_context_key, (0, pre_val, 45)))

                new_context_key = ' '.join(['без пяти', num2words(val_hour)])
                pre_val = val_hour - 1
                if pre_val < 0:
                    pre_val = 23
                pairs.append((new_context_key, (0, pre_val, 55)))

                new_context_key = ' '.join(['без десяти', num2words(val_hour)])
                pre_val = val_hour - 1
                if pre_val < 0:
                    pre_val = 23
                pairs.append((new_context_key, (0, pre_val, 50)))

            for delta_key in CONTEXT_TIME_DELTA_MINUTES:
                delta_value = CONTEXT_TIME_DELTA_MINUTES[delta_key]
                delta_val_minutes = delta_value['delta_minutes']
                if delta_val_minutes is None:
                    delta_val_minutes = 0
                delta_key_words = re.findall(r'[а-яё0-9]+', delta_key.lower())
                if 'через' in delta_key_words:
                    pairs.append((delta_key, (1, 0, delta_val_minutes)))

                if 'без' in delta_key_words:
                    pre_val = val_hour - 1
                    if pre_val < 0:
                        pre_val = 23
                    minutes = 60 - abs(delta_val_minutes)
                    new_context_key = ' '.join(
                        [delta_key, num2words(val_hour)])
                    pairs.append((new_context_key, (1, pre_val, minutes)))

        for key in CONTEXT_TIME_DELTA_HOURS:
            delta_val = CONTEXT_TIME_DELTA_HOURS[key]
            delta_val_hours = delta_val['delta_hours']
            if delta_val_hours is None:
                delta_val_hours = 0
            delta_val_minutes = delta_val['delta_minutes']
            if delta_val_minutes is None:
                delta_val_minutes = 0
            pairs.append((key, (1, delta_val_hours, delta_val_minutes)))

        for key in CONTEXT_TIME_HALF_HOURS:
            delta_val = CONTEXT_TIME_HALF_HOURS[key]
            delta_val_hours = delta_val['hours']
            if delta_val_hours is None:
                delta_val_hours = 0
            delta_val_minutes = delta_val['minutes']
            if delta_val_minutes is None:
                delta_val_minutes = 0
            pairs.append((key, (0, delta_val_hours, delta_val_minutes)))

        new_context_key = ' '.join(['без четверти час'])
        pairs.append((new_context_key, (0, 0, 45)))

    random.shuffle(pairs)
    return pairs


# ─────────────────────────────────────────
# 3. ТОКЕНИЗАЦИЯ
# ─────────────────────────────────────────
TOKEN_RE = re.compile(r"[а-яё]+", re.I)


def tok(txt: str): return TOKEN_RE.findall(txt.lower())


def build_vocab(texts, min_freq=1):
    cnt = Counter(itertools.chain.from_iterable(map(tok, texts)))
    itos = ["<pad>", "<unk>"] + [w for w, f in cnt.items() if f >= min_freq]
    stoi = {w: i for i, w in enumerate(itos)}
    return stoi, itos


def encode(tokens, stoi, max_len):
    ids = [stoi.get(t, 1) for t in tokens][:max_len]
    return ids + [0] * (max_len - len(ids))


# ─────────────────────────────────────────
# 4. DATASET
# ─────────────────────────────────────────
class TimeDS(Dataset):
    def __init__(self, pairs, stoi, max_len=12):
        self.p = pairs;
        self.stoi = stoi;
        self.L = max_len

    def __len__(self): return len(self.p)

    def __getitem__(self, i):
        txt, (lbl, h, m) = self.p[i]
        ids = encode(tok(txt), self.stoi, self.L)
        return (torch.tensor(ids),
                torch.tensor(lbl),
                torch.tensor(h),
                torch.tensor(m))


def loaders(batch=64, split=0.8):
    pairs = build_dataset()
    border = int(len(pairs) * split)
    train, valid = pairs[:border], pairs[border:]
    stoi, _ = build_vocab([t for t, _ in train])
    collate = lambda B: tuple(torch.stack(x) for x in zip(*B))
    return (DataLoader(TimeDS(train, stoi), batch, True, collate_fn=collate),
            DataLoader(TimeDS(valid, stoi), batch, False, collate_fn=collate),
            len(stoi), stoi)


# ─────────────────────────────────────────
# 5. МОДЕЛЬ
# ─────────────────────────────────────────
class TimeNet(nn.Module):
    def __init__(self, vocab, emb=256, hid=512):
        super().__init__()
        self.emb = nn.Embedding(vocab, emb, padding_idx=0)
        self.enc = nn.LSTM(emb, hid, batch_first=True, bidirectional=True)
        self.typ = nn.Linear(hid * 2, 2)  # absolute / relative
        self.hhd = nn.Linear(hid * 2, 24)  # часы (0‥23)
        self.mmd = nn.Linear(hid * 2, 60)  # минуты (0‥59)

    def forward(self, x):
        mask = (x != 0).unsqueeze(-1)
        y, _ = self.enc(self.emb(x))
        y = (y * mask).sum(1) / mask.sum(1)  # masked mean pooling
        return self.typ(y), self.hhd(y), self.mmd(y)


# ─────────────────────────────────────────
# 6. ОБУЧЕНИЕ
# ─────────────────────────────────────────
def accuracy(pred, lbl):
    return (pred.argmax(1) == lbl).float().mean().item()


def step(model, loader, opt, lossfn, device, train=True):
    if train:
        model.train()
    else:
        model.eval()
    acc_t, acc_h, acc_m, acc_full, n = 0, 0, 0, 0, 0
    for x, l, h, m in loader:
        x, l, h, m = [t.to(device) for t in (x, l, h, m)]
        if train: opt.zero_grad()
        p_t, p_h, p_m = model(x)
        loss = lossfn(p_t, l) + lossfn(p_h, h) + lossfn(p_m, m)
        if train: loss.backward(); opt.step()
        bs = len(l)
        n += bs
        acc_t += accuracy(p_t, l) * bs
        acc_h += accuracy(p_h, h) * bs
        acc_m += accuracy(p_m, m) * bs
        full = ((p_t.argmax(1) == l) & (p_h.argmax(1) == h) & (p_m.argmax(1) == m)).float().sum().item()
        acc_full += full
    return acc_t / n, acc_h / n, acc_m / n, acc_full / n


def re_train_model(model_path: str):
    device = torch.device('cpu') #torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    train_dl, val_dl, vocab, stoi = loaders()
    model = TimeNet(vocab).to(device)
    opt = torch.optim.AdamW(model.parameters(), 3e-4)
    lossfn = nn.CrossEntropyLoss()
    for ep in range(3):
        tr = step(model, train_dl, opt, lossfn, device, True)
        vl = step(model, val_dl, opt, lossfn, device, False)
        print(f"ep{ep:02d}  "
              f"T {vl[0]:.3f}  H {vl[1]:.3f}  M {vl[2]:.3f}  exact {vl[3]:.3f}")
    torch.save(model.state_dict(), model_path)


def main():
    model_ready = False
    model = None
    train_dl, val_dl, vocab, stoi = loaders()
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    # Open the file in write mode ('w') and use json.dump() to write the dictionary
    try:
        with open(TIME_PARSER_STOI_FNAME, 'w') as f:
            json.dump(stoi, f, indent=4)
        model = torch.load(TIME_PARSER_MODEL_FNAME)
        model = TimeNet(vocab).to(device)  # Instantiate your model
        model.load_state_dict(torch.load(TIME_PARSER_MODEL_FNAME))
        model.eval()
        model_ready = True
    except Exception as e:
        print(e)

    if not model_ready:
        train_dl, val_dl, vocab, stoi = loaders()
        model = TimeNet(vocab).to(device)
        opt = torch.optim.AdamW(model.parameters(), 3e-4)
        lossfn = nn.CrossEntropyLoss()
        for ep in range(3):
            tr = step(model, train_dl, opt, lossfn, device, True)
            vl = step(model, val_dl, opt, lossfn, device, False)
            print(f"ep{ep:02d}  "
                  f"T {vl[0]:.3f}  H {vl[1]:.3f}  M {vl[2]:.3f}  exact {vl[3]:.3f}")
        torch.save(model.state_dict(), TIME_PARSER_MODEL_FNAME)
    # ─ проверка на нестандартных строках
    test_sent = ["через пару часов",
                 "без четверти час",
                 "полвторого",
                 "через минуту",
                 "двадцать один сорок три",
                 'Будильник на семнадцать ноль ноль',
                 'Будильник на семнадцать ноль один',
                 'будильник на девять двадцать один',
                 'будильник на девять двадцать одну',
                 'будильник на восемь пятдесят пять',
                 'будильник на восемь пятьдесят пять',
                 'напомни в восемь тридцать два сделать зарядку',
                 'напомни в восемь тридцать две сделать зарядку',
                 'Забукай встречу через четверть часа встречаемся с Ивановыми',
                 'Напомни в одиннадцать тридцать попить воды',
                 'Напомни через минутку попить воды',
                 'Напомни завтра в девять ноль-ноль позвонить маме',
                 'Напомни завтра в девять ноль ноль позвонить маме',
                 'Будильник на восемь ноль ноль',
                 'Напомни через пару минут попить воды',
                 'Напомни завтра без десяти двенадцать позвонить маме',
                 'Через полчаса напомни мне сделать зарядку',
                 'Давай встретимся часов через пять',
                 'Поставь будильник на девять ровно',
                 'Через полчаса напомни выпить таблетку',
                 'Организуй встречу полтретьего с командой',
                 'Давай встретимся без пятнадцати шесть',
                 'Будильник через два часа',
                 'Напомни завтра в девять ровно позвонить папе',
                 'Поставь будильник на шесть сорок пять',
                 'Организуй встречу в пятницу в пятнадцать тридцать с клиентом',
                 'Давай встретимся через два часа',
                 'Давай встретимся через пару часов',
                 'Давай встретимся часа через три',
                 ]
    words_to_exclude = ["", "без", "что", "в", "на", "мне", "напомни", "будильник",
                        "встреча", "встречу", "встретимся", "напомни", "поставь", "организуй",
                        "забукай", "завтра", "послезавтра", "давай", "давайте", "", ""]

    for text in test_sent:
        intent, ipat = detect_intent(text)

        phrase_words = []

        if intent:
            phrase = extract_message(text, ipat)
            if phrase:
                phrase_words = re.findall(r'[а-яё0-9]+', phrase.lower())
        words = re.findall(r'[а-яё0-9]+', text.lower())
        filtered_words = []
        word_len = len(words)
        i = 0
        while i < word_len:
            word = words[i]
            if word in words_to_exclude:
                i += 1
                continue

            if word in phrase_words:
                i += 1
                continue

            filtered_words.append(word)
            i += 1

        filtered_text = ' '.join(filtered_words)

        ids = torch.tensor([encode(tok(filtered_text), stoi, 12)]).to(device)
        pt, ph, pm = [t.softmax(1) for t in model(ids)]
        lbl = ["ABS", "Δ", "-Δ"]
        print(f"{text:25s} → {lbl[pt.argmax()]}  {ph.argmax().item():02d}:{pm.argmax().item():02d}")


if __name__ == "__main__":
    main()
