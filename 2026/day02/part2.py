
from pathlib import Path
from collections import Counter

def get_input(filename: str) -> str:
    '''Read input file and returns a list of text clean lines (removes end of line characters).'''
    
    file_path = Path(__file__).parent / filename
    with file_path.open() as f:
        input_lines = []
        while line := f.readline():
            input_lines.append(line.strip())
    
    return input_lines[0]


def solve(data):
    pattern = "roygbv"
    available = Counter(data)
    pos = 0
    total_distance = 0
    new_program = []

    for _ in range(len(data)):
        # Check colors from distance 6 to distancia 1
        for step in range(6):
            idx = (pos - step) % 6
            color = pattern[idx]

            if available[color] > 0:
                available[color] -= 1
                total_distance += 6 - step
                pos = idx
                new_program.append(color)
                break

    return total_distance
    

if __name__ == '__main__':
    assert solve("rybryb") == 32
    assert solve("vrvbvg") == 33
    assert solve("groovyyoyo") == 55
    assert solve("roygbvroygbvroygbv") == 103
    print(f'Solution: {solve(get_input('input.txt'))}')
