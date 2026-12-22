
from pathlib import Path
from datetime import datetime, timezone
import argparse
import base64
import csv
import hashlib
import json
import os
import random
import shutil
import subprocess
import tempfile
import threading
import time
import zipfile

import boto3
import psutil
from botocore.config import Config


# ==========================================
# 1. PROJECT CONFIGURATION
# ==========================================

ROOT = Path(__file__).resolve().parents[1]

PASSWORD = ROOT / 'config/restic-password.local.txt'

ENDPOINT = 'http://127.0.0.1:9000'

STRATEGIES = [
    'no_backup',
    'full',
    'incremental',
    'immutable'
]


# ==========================================
# 2. SHA256 AND SUPPORT FUNCTIONS
# ==========================================

def sha(path, algo='sha256'):

    h = hashlib.new(algo)

    with path.open('rb') as f:

        for chunk in iter(
            lambda: f.read(1024 * 1024), b''
        ):
            h.update(chunk)

    return h


def manifest(folder):

    return {
        p.relative_to(folder).as_posix():
        sha(p).hexdigest()

        for p in sorted(folder.rglob('*'))

        if p.is_file()
    }


def save_json(path, value):

    path.write_text(
        json.dumps(value, indent=2, default=str),
        encoding='utf-8'
    )


def append_csv(path, row):

    fresh = not path.exists()

    with path.open(
        'a', newline='', encoding='utf-8'
    ) as f:

        w = csv.DictWriter(
            f,
            fieldnames=list(row)
        )

        if fresh:
            w.writeheader()

        w.writerow(row)


def size(folder):

    return sum(
        p.stat().st_size
        for p in folder.rglob('*')
        if p.is_file()
    )


# ==========================================
# 3. RESTIC BACKUP AND RESTORE
# ==========================================

def restic(repo, cwd, env, log, *args):

    result = subprocess.run(
        [
            'restic',
            '-r',
            str(repo),
            *map(str, args)
        ],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace'
    )

    log.write_text(
        result.stdout + '\n' + result.stderr,
        encoding='utf-8'
    )

    if result.returncode:

        raise RuntimeError(
            f'Restic exit {result.returncode}: '
            f'{log.name}'
        )

    return result.stdout


def backup(repo, cwd, env, log, init):

    if init:

        repo.mkdir(parents=True)

        restic(
            repo,
            cwd,
            env,
            log.with_name(
                log.stem + '_init.log'
            ),
            'init'
        )

    raw = restic(
        repo,
        cwd,
        env,
        log,
        '--json',
        'backup',
        'source'
    )

    return next(

        json.loads(line)['snapshot_id']

        for line in raw.splitlines()

        if line.strip()

        and json.loads(line).get(
            'message_type'
        ) == 'summary'
    )


# ==========================================
# 4. ARCHIVE RESTIC REPOSITORY
# ==========================================

def archive_repo(repo, archive):

    with zipfile.ZipFile(

        archive,

        'w',

        compression=zipfile.ZIP_STORED

    ) as z:

        for p in sorted(repo.rglob('*')):

            if p.is_file():

                z.write(
                    p,
                    p.relative_to(repo).as_posix()
                )


# ==========================================
# 5. UPLOAD IMMUTABLE BACKUP TO MINIO
# ==========================================

def upload(s3, bucket, archive, key):

    checksum = sha(archive).hexdigest()

    md5 = base64.b64encode(
        sha(archive, 'md5').digest()
    ).decode('ascii')

    with archive.open('rb') as f:

        res = s3.put_object(

            Bucket=bucket,

            Key=key,

            Body=f,

            ContentLength=archive.stat().st_size,

            ContentMD5=md5
        )

    version = res.get('VersionId')

    if not version or version == 'null':

        raise RuntimeError(
            'Versioning is not enabled'
        )

    retention = s3.get_object_retention(

        Bucket=bucket,

        Key=key,

        VersionId=version

    )['Retention']

    if (

        retention['Mode'] != 'COMPLIANCE'

        or retention['RetainUntilDate']
        <= datetime.now(timezone.utc)
    ):

        raise RuntimeError(
            'Object retention is not active'
        )

    return {

        'key': key,

        'version': version,

        'sha256': checksum,

        'retention': retention,

        'bytes': archive.stat().st_size
    }


# ==========================================
# 6. DOWNLOAD IMMUTABLE BACKUP
# ==========================================

def download_repo(s3, bucket, obj, folder):

    archive = folder / 'repository.zip'

    body = s3.get_object(

        Bucket=bucket,

        Key=obj['key'],

        VersionId=obj['version']

    )['Body']

    try:

        with archive.open('wb') as f:

            shutil.copyfileobj(
                body,
                f,
                1024 * 1024
            )

    finally:

        body.close()

    if sha(archive).hexdigest() != obj['sha256']:

        raise RuntimeError(
            'Remote archive SHA256 mismatch'
        )

    repo = folder / 'repository'

    repo.mkdir()

    with zipfile.ZipFile(archive) as z:

        for item in z.infolist():

            target = (
                repo / item.filename
            ).resolve()

            if not target.is_relative_to(
                repo.resolve()
            ):

                raise RuntimeError(
                    'Invalid archive member'
                )

        z.extractall(repo)

    return repo


# ==========================================
# 7. CPU AND RAM MONITORING
# ==========================================

class Meter:

    def __init__(self):

        self.stop = threading.Event()

        self.samples = []

        self.peak = 0

        self.proc = psutil.Process()


    def sample(self):

        self.samples.append(
            psutil.cpu_percent(interval=None)
        )

        rss = 0

        processes = [

            self.proc

        ] + self.proc.children(
            recursive=True
        )

        for p in processes:

            try:

                rss += p.memory_info().rss

            except (

                psutil.NoSuchProcess,

                psutil.AccessDenied

            ):

                pass

        self.peak = max(
            self.peak,
            rss
        )


    def loop(self):

        psutil.cpu_percent(interval=None)

        while not self.stop.wait(0.1):

            self.sample()


    def __enter__(self):

        self.sample()

        self.thread = threading.Thread(

            target=self.loop,

            daemon=True
        )

        self.thread.start()

        return self


    def __exit__(self, *exc):

        self.stop.set()

        self.thread.join()

        self.sample()


    def values(self):

        cpu = round(

            sum(self.samples)
            / len(self.samples),

            3
        )

        ram = round(

            self.peak / 1024**2,

            3
        )

        return cpu, ram


# ==========================================
# 8. SAFE FAILURE INJECTION
# ==========================================

def build_fixture(
    source,
    destination,
    keys,
    affected,
    scenario
):

    """
    Create a separate experimental fixture.

    Original dataset is never modified.

    Ransomware is represented by inert
    placeholder files, not real encryption.
    """

    destination.mkdir()

    for k in keys:

        target = destination / k

        if k in affected:

            if scenario == 'data_loss':

                continue

            target.parent.mkdir(

                parents=True,

                exist_ok=True
            )

            marker = (

                'LAB_CORRUPTION_FIXTURE\n'

                if scenario == 'corruption'

                else
                'LAB_UNAVAILABLE_RANSOMWARE_FIXTURE\n'
            )

            target.write_text(

                marker,

                encoding='ascii'
            )

        else:

            target.parent.mkdir(

                parents=True,

                exist_ok=True
            )

            shutil.copy2(

                source / k,

                target
            )


# ==========================================
# 9. INTEGRITY VERIFICATION
# ==========================================

def correct(actual, expected):

    return sum(

        actual.get(k) == v

        for k, v in expected.items()
    )


# ==========================================
# 10. MAIN PROGRAM
# ==========================================

def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(

        '--repeats',

        type=int,

        default=3,

        choices=range(1, 11)
    )

    # FIX FOR PYTHON 3.14
    # Do not use an unescaped percent sign
    # in argparse help strings.

    parser.add_argument(

        '--smoke',

        action='store_true',

        help=(
            'Only seed 42, 30 percent '
            'data loss and normal drill'
        )
    )

    args = parser.parse_args()


    # ======================================
    # 11. VALIDATE ENVIRONMENT
    # ======================================

    if (

        not PASSWORD.is_file()

        or not shutil.which('restic')
    ):

        raise SystemExit(

            'Complete backup pilot (04) first'
        )

    if (

        not os.getenv('MINIO_ROOT_USER')

        or not os.getenv('MINIO_ROOT_PASSWORD')
    ):

        raise SystemExit(

            'Set the existing MinIO '
            'credentials in this terminal'
        )

    clean = ROOT / 'dataset/clean'

    with (

        ROOT / 'dataset/manifest/files.csv'

    ).open(

        encoding='utf-8-sig',

        newline=''

    ) as f:

        expected_clean = {

            row['path']: row['sha256']

            for row in csv.DictReader(f)
        }

    if (

        not expected_clean

        or manifest(clean) != expected_clean
    ):

        raise SystemExit(

            'Clean dataset differs from manifest; '
            'check before experiment'
        )

    synth = sorted(

        (ROOT / 'dataset/synthetic').glob('*.bin')
    )

    if len(synth) < 50:

        raise SystemExit(

            'Run 03_generate_synthetic.py first'
        )


    # ======================================
    # 12. CONFIGURE RESTIC
    # ======================================

    env = os.environ.copy()

    for k in (

        'RESTIC_PASSWORD',

        'RESTIC_PASSWORD_COMMAND',

        'RESTIC_REPOSITORY',

        'RESTIC_REPOSITORY_FILE'
    ):

        env.pop(k, None)

    env['RESTIC_PASSWORD_FILE'] = str(
        PASSWORD
    )


    # ======================================
    # 13. CONNECT TO MINIO
    # ======================================

    s3 = boto3.client(

        's3',

        endpoint_url=ENDPOINT,

        aws_access_key_id=os.environ[
            'MINIO_ROOT_USER'
        ],

        aws_secret_access_key=os.environ[
            'MINIO_ROOT_PASSWORD'
        ],

        region_name='us-east-1',

        config=Config(

            signature_version='s3v4',

            s3={
                'addressing_style': 'path'
            },

            request_checksum_calculation=(
                'when_required'
            ),

            response_checksum_validation=(
                'when_required'
            )
        )
    )

    s3.list_buckets()


    # ======================================
    # 14. CREATE EXPERIMENT DIRECTORIES
    # ======================================

    run = datetime.now(timezone.utc).strftime(

        '%Y%m%d-%H%M%S-%f'
    )

    label = (

        'smoke_'

        if args.smoke

        else 'experiment_'

    ) + run

    out = ROOT / 'results/raw' / label

    work = ROOT / 'workspace' / label

    repos = ROOT / 'backups' / label

    for p in (out, work, repos):

        p.mkdir(parents=True)

    logs = out / 'logs'

    logs.mkdir()


    # ======================================
    # 15. EXPERIMENT MATRIX
    # ======================================

    cases = [('normal', 0)] + (

        [('data_loss', 30)]

        if args.smoke

        else [

            (s, p)

            for s in (

                'data_loss',

                'corruption',

                'ransomware_sim'
            )

            for p in (30, 100)
        ]
    )

    seeds = list(

        range(

            42,

            42 + (

                1

                if args.smoke

                else args.repeats
            )
        )
    )

    total = (

        len(seeds)

        * len(cases)

        * len(STRATEGIES)
    )

    config = {

        'seeds': seeds,

        'cases': cases,

        'strategies': STRATEGIES,

        'expected_rows': total,

        'dataset_count': len(expected_clean),

        'dataset_bytes': size(clean),

        'retention_days': 1,

        'rpo_definition': (

            'Measured common replay age from T2 '
            'data capture to T3 reference incident; '
            'not business RPO target'
        ),

        'rto_definition': (

            'After fixture creation through recovery '
            'and SHA256 verification; snapshot target, '
            'not service recovery; null if target not met'
        ),

        'recovery_policy': (

            'Restore full snapshot into fresh location; '
            'preserve valid T3 survivors and replace '
            'only affected T2 files in disposable fixture'
        ),

        'cpu': (

            'Whole-system sampled CPU; RSS is Python '
            'plus child processes, excludes Docker memory'
        ),

        'storage': (

            'Logical repository file bytes or sum '
            'of retained remote archive bytes, '
            'excludes filesystem/MinIO metadata overhead'
        ),

        'smoke': args.smoke
    }

    save_json(

        out / 'experiment_config.json',

        config
    )

    print(

        'RESULTS:', out,

        flush=True
    )

    count = 0


    # ======================================
    # 16. EXECUTE MULTIPLE SEEDS
    # ======================================

    for seed in seeds:

        trial = work / f'seed_{seed}'

        trial.mkdir()

        source = trial / 'source'

        shutil.copytree(

            clean,

            source
        )

        order = synth.copy()

        random.Random(seed).shuffle(order)

        inc = (

            repos

            / f'seed_{seed}'

            / 'incremental'
        )

        full_root = (

            repos

            / f'seed_{seed}'

            / 'full'
        )

        bucket = f'rrlab-exp-{run}-{seed}'

        s3.create_bucket(

            Bucket=bucket,

            ObjectLockEnabledForBucket=True
        )

        s3.put_object_lock_configuration(

            Bucket=bucket,

            ObjectLockConfiguration={

                'ObjectLockEnabled': 'Enabled',

                'Rule': {

                    'DefaultRetention': {

                        'Mode': 'COMPLIANCE',

                        'Days': 1
                    }
                }
            }
        )

        objects = []

        cumulative_remote = 0

        local_full = None

        full_id = inc_id = None


        # ==================================
        # 17. BACKUP T0, T1, T2
        # ==================================

        for stage in range(3):

            if stage:

                target = source / 'synthetic'

                target.mkdir(exist_ok=True)

                for p in order[
                    (stage - 1) * 20:
                    stage * 20
                ]:

                    shutil.copy2(

                        p,

                        target / p.name
                    )

            captured = datetime.now(timezone.utc)

            stage_manifest = manifest(source)

            save_json(

                out / f'seed_{seed}_t{stage}.json',

                stage_manifest
            )

            local_full = full_root / f't{stage}'

            timing = {}

            local_strategies = (

                ['full', 'incremental']

                if (seed + stage) % 2 == 0

                else ['incremental', 'full']
            )

            for strategy in local_strategies:

                t = time.perf_counter()


                # ==========================
                # FULL BACKUP
                # ==========================

                if strategy == 'full':

                    full_id = backup(

                        local_full,

                        trial,

                        env,

                        logs / (
                            f'{seed}_full_t{stage}.log'
                        ),

                        True
                    )

                    snap = full_id

                    nbytes = size(full_root)


                # ==========================
                # INCREMENTAL BACKUP
                # ==========================

                else:

                    inc_id = backup(

                        inc,

                        trial,

                        env,

                        logs / (
                            f'{seed}_incremental_t{stage}.log'
                        ),

                        stage == 0
                    )

                    snap = inc_id

                    nbytes = size(inc)

                timing[strategy] = (

                    time.perf_counter() - t
                )

                append_csv(

                    out / 'backup_metrics.csv',

                    {

                        'seed': seed,

                        'stage': stage,

                        'strategy': strategy,

                        'snapshot': snap,

                        'captured_utc':
                            captured.isoformat(),

                        'backup_seconds': round(

                            timing[strategy], 6
                        ),

                        'pack_upload_seconds': 0,

                        'storage_bytes': nbytes,

                        'local_staging_bytes': 0
                    }
                )


            # ==============================
            # IMMUTABLE BACKUP
            # ==============================

            t = time.perf_counter()

            with tempfile.TemporaryDirectory(

                prefix='pack_',

                dir=trial

            ) as tmp:

                archive = (

                    Path(tmp) / 'repository.zip'
                )

                archive_repo(

                    inc,

                    archive
                )

                obj = upload(

                    s3,

                    bucket,

                    archive,

                    f't{stage}.zip'
                )

            extra_time = (

                time.perf_counter() - t
            )

            cumulative_remote += obj['bytes']

            objects.append(obj)

            append_csv(

                out / 'backup_metrics.csv',

                {

                    'seed': seed,

                    'stage': stage,

                    'strategy': 'immutable',

                    'snapshot': inc_id,

                    'captured_utc':
                        captured.isoformat(),

                    'backup_seconds': round(

                        timing['incremental']
                        + extra_time,

                        6
                    ),

                    'pack_upload_seconds': round(

                        extra_time,

                        6
                    ),

                    'storage_bytes':
                        cumulative_remote,

                    'local_staging_bytes':
                        size(inc)
                }
            )

            print(

                f'Seed {seed}: T{stage} backed up '
                f'({len(stage_manifest)} files)',

                flush=True
            )


        # ==================================
        # 18. T3 - UNBACKED DATA
        # ==================================

        clean_snapshot = stage_manifest

        last_capture = captured

        for p in order[40:50]:

            shutil.copy2(

                p,

                source / 'synthetic' / p.name
            )

        preincident = manifest(source)

        incident = datetime.now(timezone.utc)

        rpo_age = (

            incident - last_capture

        ).total_seconds()

        save_json(

            out / f'seed_{seed}_preincident.json',

            preincident
        )

        save_json(

            out / f'seed_{seed}_object_versions.json',

            {

                'bucket': bucket,

                'objects': objects
            }
        )

        keys = sorted(preincident)


        # ==================================
        # 19. FAILURE INJECTION SCENARIOS
        # ==================================

        for scenario, severity in cases:

            affected = set(

                random.Random(

                    seed * 1000 + severity

                ).sample(

                    keys,

                    len(keys) * severity // 100
                )
            )

            save_json(

                out / (
                    f'seed_{seed}_{scenario}_'
                    f'{severity}_fault.json'
                ),

                {

                    'affected': sorted(affected),

                    'severity': severity,

                    'scenario': scenario
                }
            )

            strategy_order = STRATEGIES.copy()

            random.Random(

                seed * 100 + severity

            ).shuffle(strategy_order)


            # ==============================
            # 20. RECOVERY EXPERIMENT
            # ==============================

            for strategy in strategy_order:

                with tempfile.TemporaryDirectory(

                    prefix='recovery_',

                    dir=trial

                ) as tmp:

                    temp = Path(tmp)

                    fixture = temp / 'fixture'

                    build_fixture(

                        source,

                        fixture,

                        keys,

                        affected,

                        scenario
                    )

                    failure = ''

                    snapshot_match = None

                    start = time.perf_counter()

                    with Meter() as meter:

                        try:

                            actual = manifest(
                                fixture
                            )

                            if strategy != 'no_backup':

                                repo = (

                                    local_full

                                    if strategy == 'full'

                                    else inc
                                )

                                snapshot = (

                                    full_id

                                    if strategy == 'full'

                                    else inc_id
                                )


                                # ==================
                                # IMMUTABLE RESTORE
                                # ==================

                                if strategy == 'immutable':

                                    repo = download_repo(

                                        s3,

                                        bucket,

                                        objects[-1],

                                        temp
                                    )

                                dest = temp / 'restore'

                                restic(

                                    repo,

                                    trial,

                                    env,

                                    logs / (

                                        f'{seed}_{scenario}_'

                                        f'{severity}_{strategy}.log'
                                    ),

                                    'restore',

                                    snapshot,

                                    '--target',

                                    dest
                                )

                                restored = (

                                    dest / 'source'
                                )

                                restored_manifest = (

                                    manifest(restored)
                                )

                                snapshot_match = (

                                    restored_manifest
                                    == clean_snapshot
                                )

                                if not snapshot_match:

                                    raise RuntimeError(

                                        'Snapshot manifest mismatch'
                                    )

                                # Preserve valid T3 data.
                                # Restore affected T2 files
                                # into the disposable fixture.

                                for k, v in clean_snapshot.items():

                                    if actual.get(k) != v:

                                        target = fixture / k

                                        target.parent.mkdir(

                                            parents=True,

                                            exist_ok=True
                                        )

                                        shutil.copy2(

                                            restored / k,

                                            target
                                        )

                        except Exception as exc:

                            failure = (

                                f'{type(exc).__name__}: {exc}'
                            )


                        # ==========================
                        # 21. SHA256 VERIFICATION
                        # ==========================

                        actual = manifest(fixture)

                        good_snapshot = correct(

                            actual,

                            clean_snapshot
                        )

                        good_pre = correct(

                            actual,

                            preincident
                        )

                    elapsed = (

                        time.perf_counter() - start
                    )

                    cpu, ram = meter.values()

                    reached = (

                        good_snapshot
                        == len(clean_snapshot)

                        and not failure
                    )

                    status = (

                        'ERROR'

                        if failure

                        else 'PASS'

                        if good_pre == len(preincident)

                        else 'PARTIAL'
                    )


                    # ==========================
                    # 22. SAVE RECOVERY METRICS
                    # ==========================

                    append_csv(

                        out / 'recovery_metrics.csv',

                        {

                            'seed': seed,

                            'scenario': scenario,

                            'damage_pct': severity,

                            'strategy': strategy,

                            'affected_files':
                                len(affected),

                            'snapshot_files':
                                len(clean_snapshot),

                            'preincident_files':
                                len(preincident),

                            'snapshot_correct':
                                good_snapshot,

                            'preincident_correct':
                                good_pre,

                            'missing_or_wrong_preincident':

                                len(preincident)
                                - good_pre,

                            'snapshot_success_pct': round(

                                100 * good_snapshot
                                / len(clean_snapshot),

                                6
                            ),

                            'preincident_success_pct': round(

                                100 * good_pre
                                / len(preincident),

                                6
                            ),

                            'rpo_seconds': (

                                round(rpo_age, 6)

                                if (

                                    strategy != 'no_backup'

                                    and reached
                                )

                                else None
                            ),

                            'rto_snapshot_seconds': (

                                round(elapsed, 6)

                                if (

                                    strategy != 'no_backup'

                                    and reached
                                )

                                else None
                            ),

                            'attempt_seconds': round(

                                elapsed,

                                6
                            ),

                            'system_cpu_pct': cpu,

                            'process_peak_rss_mib': ram,

                            'restored_snapshot_hash_match':

                                snapshot_match,

                            'status': status,

                            'error': failure
                        }
                    )

                    count += 1

                    print(

                        f'[{count}/{total}] '

                        f'{seed} '

                        f'{scenario} '

                        f'{severity}% '

                        f'{strategy}: '

                        f'{good_pre}/{len(preincident)} '

                        f'| {status}',

                        flush=True
                    )


    # ======================================
    # 23. COMPLETE EXPERIMENT
    # ======================================

    save_json(

        out / 'completed.json',

        {

            'rows': count,

            'expected': total
        }
    )

    print(

        'EXPERIMENT COMPLETED:',

        out,

        flush=True
    )


if __name__ == '__main__':

    main()
