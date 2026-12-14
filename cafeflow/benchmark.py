"""Repeat the report matrix with the standard library only.

Run: python -m cafeflow.benchmark --output thuc_nghiem_moi
"""
import argparse
import csv
import json
import statistics
import tempfile
from dataclasses import replace
from pathlib import Path
from .demo import make_demo
from .experiments import compare, snapshot, input_hash, timestamp
from .scheduling import simulate, ALGORITHMS
from .storage import Store


def run(output, counts=(100, 300, 500), seeds=range(20261001, 20261011)):
    output=Path(output)
    output.mkdir(parents=True,exist_ok=False)
    (output/'inputs').mkdir()
    rows=[]
    with tempfile.TemporaryDirectory(prefix='cafeflow_benchmark_',dir=output) as temp:
        store=Store(Path(temp)/'benchmark.db')
        try:
            for count in counts:
                for seed in seeds:
                    orders=make_demo(store,count,seed)
                    (output/'inputs'/f'orders_{count}_seed_{seed}.json').write_text(json.dumps(snapshot(orders),ensure_ascii=False,indent=2),encoding='utf-8')
                    results=list(compare(orders).results)
                    results.append(replace(simulate(orders,ALGORITHMS[2],batching=False),algorithm='Priority + Aging (không gộp)'))
                    for r in results:
                        rows.append(dict(size=count,seed=seed,algorithm=r.algorithm,input_sha256=input_hash(orders),
                            average_wait=r.average_wait,average_turnaround=r.average_turnaround,max_wait=r.max_wait,finish=r.finish,busy=r.busy))
        finally:
            store.close()
    with (output/'runs.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    summary=[]
    for count in counts:
        for name in [*ALGORITHMS,'Priority + Aging (không gộp)']:
            group=[r for r in rows if r['size']==count and r['algorithm']==name]
            vals=[r['average_wait'] for r in group]
            summary.append(dict(size=count,algorithm=name,runs=len(group),mean_wait=statistics.mean(vals),
                std_wait=statistics.stdev(vals) if len(vals)>1 else 0,mean_finish=statistics.mean(r['finish'] for r in group)))
    with (output/'summary.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(summary[0]));writer.writeheader();writer.writerows(summary)
    (output/'metadata.json').write_text(json.dumps({'created_at':timestamp(),'counts':list(counts),'seeds':list(seeds),
        'aging_s':120,'batch_factor':.75,'max_batch_orders':4,'baristas':1},indent=2),encoding='utf-8')
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser(description='Lặp lại ma trận thực nghiệm CafeFlow')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    run(args.output)
    print('Đã hoàn tất 120 lần chạy:',args.output.resolve())
