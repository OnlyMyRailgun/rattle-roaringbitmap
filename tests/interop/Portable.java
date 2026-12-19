// SPDX-License-Identifier: MIT OR Apache-2.0
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.nio.file.Path;
import org.roaringbitmap.RoaringBitmap;

public final class Portable {
    public static void main(String[] args) throws Exception {
        var input = ByteBuffer.wrap(Files.readAllBytes(Path.of(args[1]))).order(ByteOrder.LITTLE_ENDIAN);
        var bitmap = new RoaringBitmap();
        ByteBuffer output;
        switch (args[0]) {
            case "decode" -> {
                bitmap.deserialize(input);
                output = ByteBuffer.allocate(4 * bitmap.getCardinality()).order(ByteOrder.LITTLE_ENDIAN);
                output.asIntBuffer().put(bitmap.toArray());
            }
            case "encode", "optimize" -> {
                while (input.hasRemaining()) bitmap.add(input.getInt());
                if (args[0].equals("optimize")) bitmap.runOptimize();
                else bitmap.removeRunCompression();
                output = ByteBuffer.allocate(bitmap.serializedSizeInBytes()).order(ByteOrder.LITTLE_ENDIAN);
                bitmap.serialize(output);
            }
            default -> throw new IllegalArgumentException(args[0]);
        }
        Files.write(Path.of(args[2]), output.array());
    }
}
