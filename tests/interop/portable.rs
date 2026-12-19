// SPDX-License-Identifier: MIT OR Apache-2.0
use roaring::RoaringBitmap;
use std::{env, fs, io};

fn main() -> io::Result<()> {
    let args: Vec<_> = env::args_os().collect();
    let data = fs::read(&args[2])?;
    let mut out = Vec::new();
    match args[1].to_str().unwrap() {
        "decode" => {
            let bitmap = RoaringBitmap::deserialize_from(data.as_slice())?;
            for value in bitmap {
                out.extend(value.to_le_bytes());
            }
        }
        mode @ ("encode" | "optimize") => {
            assert_eq!(data.len() % 4, 0);
            let mut bitmap = RoaringBitmap::new();
            for word in data.chunks_exact(4) {
                bitmap.insert(u32::from_le_bytes(word.try_into().unwrap()));
            }
            if mode == "optimize" {
                bitmap.optimize();
            } else {
                bitmap.remove_run_compression();
            }
            bitmap.serialize_into(&mut out)?;
        }
        _ => panic!("unknown operation"),
    }
    fs::write(&args[3], out)
}
